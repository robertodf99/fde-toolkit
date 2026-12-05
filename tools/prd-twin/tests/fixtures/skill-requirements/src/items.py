"""Synthetic in-memory item API; no network, persistence or real data."""


def create_item(store, activity, key, label, visible=True):
    if key in store:
        raise ValueError('duplicate key')
    store[key] = dict(key=key, label=label, visible=visible)
    activity.append(dict(key=key, action='created'))
    return store[key]


def update_item(store, activity, key, label):
    item = get_item(store, key)
    item['label'] = label
    activity.append(dict(key=key, action='updated'))
    return item


def get_item(store, key):
    return store[key]


def list_visible_items(store):
    return [dict(key=item['key'], label=item['label'])
            for item in store.values() if item['visible']]


def list_activity(activity, key):
    return [event for event in reversed(activity) if event['key'] == key]
