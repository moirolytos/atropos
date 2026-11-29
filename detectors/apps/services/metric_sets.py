"""Account-owned runtime sets: explicit metric × detector bindings."""
import copy
import hashlib
import json
import math
import re

from ..registry import DETECTOR_NAMES, validate_bindings

RELATIVE = re.compile(r'now(?:[+-]\d+[smhdwMy])*(?:/[smhdwMy])?')


def definition_id(name):
    return 'promql_' + hashlib.sha256(name.encode()).hexdigest()[:24]


def catalog_metrics(workspace):
    metrics = copy.deepcopy(workspace.get('metrics', []))
    for item in workspace.get('definitions', []):
        metrics.append({**copy.deepcopy(item), 'id': definition_id(item['name']), 'kind': 'promql',
                        'measurement': item['name'], 'field': 'value', 'series': [], 'detectors': {}, 'peers': []})
    return metrics


def detector_instances(bindings):
    if not isinstance(bindings, dict):
        raise ValueError('Некорректные привязки детекторов.')
    result = []
    for uid, config in bindings.items():
        if not isinstance(uid, str) or not uid or len(uid) > 160 or not isinstance(config, dict):
            raise ValueError('Некорректный экземпляр детектора.')
        if uid in DETECTOR_NAMES and 'kind' not in config:
            item = {'id': uid, 'kind': uid, 'name': uid, 'parameters': config}
        else:
            if set(config) != {'kind', 'name', 'parameters'}:
                raise ValueError('Экземпляр детектора должен содержать kind, name и parameters.')
            item = {'id': uid, **config}
        if not isinstance(item['name'], str) or not re.fullmatch(r'[a-zA-Z_:][a-zA-Z0-9_:]*', item['name']):
            raise ValueError('Укажите имя реакции из латинских букв, цифр и подчёркиваний.')
        if not isinstance(item['kind'], str) or item['kind'] not in DETECTOR_NAMES:
            raise ValueError('Неизвестный детектор.')
        validate_bindings({item['kind']: item['parameters']})
        result.append(copy.deepcopy(item))
    return result


def normalize_time(expression):
    if not isinstance(expression, str):
        raise ValueError('Укажите относительное время, например now() - 5m.')
    value = re.sub(r'\s+', '', expression).replace('now()', 'now')
    if not RELATIVE.fullmatch(value):
        raise ValueError('Укажите относительное время, например now() - 5m или now().')
    return value


def validate_metric_set(item, metrics):
    fields = {'id', 'name', 'start', 'end', 'refresh_seconds', 'members'}
    if not isinstance(item, dict) or not fields <= set(item) <= fields | {'second_layer'}:
        raise ValueError('Некорректная конфигурация сета.')
    if any(not isinstance(item[k], str) or not item[k].strip() or len(item[k]) > 160 for k in ('id', 'name')):
        raise ValueError('Укажите ID и имя сета длиной до 160 символов.')
    interval = item['refresh_seconds']
    if type(interval) not in (int, float) or not math.isfinite(interval) or interval < 1:
        raise ValueError('Интервал обновления должен быть не меньше 1 секунды.')
    if not isinstance(item['members'], list) or not (item['members'] or 'second_layer' in item):
        raise ValueError('Добавьте обычную метрику или настройте входы второго слоя.')
    known, seen, reaction_names = {m['id'] for m in metrics}, set(), set()
    for member in item['members']:
        if not isinstance(member, dict) or set(member) != {'metric_id', 'detectors', 'peers'}:
            raise ValueError('Участник сета должен содержать metric_id, detectors и peers.')
        uid = member['metric_id']
        if not isinstance(uid, str) or uid not in known:
            raise ValueError('Метрика сета не принадлежит этой учётке.')
        if uid in seen:
            raise ValueError('Объедините детекторы одной метрики в одном участнике сета.')
        seen.add(uid)
        bindings = member['detectors']
        for instance in detector_instances(bindings):
            if instance['id'] not in DETECTOR_NAMES:
                if instance['name'] in reaction_names or instance['name'] in {m['name'] for m in metrics if 'name' in m}:
                    raise ValueError('Имена реакций в сете должны быть уникальны и отличаться от имён метрик.')
                reaction_names.add(instance['name'])
        peers = member['peers']
        if (not isinstance(peers, list) or any(not isinstance(p, str) or p not in known or p == uid for p in peers)
                or len(set(peers)) != len(peers)):
            raise ValueError('Связанные метрики сета не принадлежат этой учётке или повторяются.')
    result = copy.deepcopy(item)
    if 'second_layer' in item:
        layer = item['second_layer']
        if not isinstance(layer, dict) or set(layer) != {'name', 'inputs', 'threshold'}:
            raise ValueError('Укажите имя, входы и порог второго слоя.')
        name, inputs, threshold = layer['name'], layer['inputs'], layer['threshold']
        if (not isinstance(name, str) or not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_]{0,100}', name)
                or name in reaction_names or name in {m['name'] for m in metrics}):
            raise ValueError('Укажите уникальное имя реакции второго слоя из латинских букв, цифр и подчёркиваний.')
        if type(threshold) not in (int, float) or not 0 < threshold < 1:
            raise ValueError('Порог второго слоя должен быть между 0 и 1.')
        if not isinstance(inputs, list) or not 2 <= len(inputs) <= 16:
            raise ValueError('Выберите от 2 до 16 входных рядов второго слоя.')
        selectors = set()
        for feature in inputs:
            if (not isinstance(feature, dict) or set(feature) != {'metric_id', 'labels'}
                    or not isinstance(feature['metric_id'], str) or feature['metric_id'] not in known
                    or not isinstance(feature['labels'], dict) or not all(
                        isinstance(k, str) and k and isinstance(v, str) for k, v in feature['labels'].items()
                    )):
                raise ValueError('Для каждого входа выберите метрику из каталога и укажите строковые лейблы.')
            selector = feature['metric_id'], tuple(sorted(feature['labels'].items()))
            if selector in selectors:
                raise ValueError('Входные ряды второго слоя должны различаться.')
            selectors.add(selector)
    result.update(name=item['name'].strip(), start=normalize_time(item['start']), end=normalize_time(item['end']))
    try:
        json.dumps(result, allow_nan=False)
    except (ValueError, TypeError):
        raise ValueError('Параметры сета должны содержать конечные значения JSON.') from None
    return result
