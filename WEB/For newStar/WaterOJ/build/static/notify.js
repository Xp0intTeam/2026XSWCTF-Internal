(function () {
    'use strict';

    var root = document.getElementById('notify-root');
    var trigger = document.getElementById('notify-trigger');
    var panel = document.getElementById('notify-panel');
    var list = document.getElementById('notify-list');
    var empty = document.getElementById('notify-empty');
    var dot = document.getElementById('notify-dot');
    var clear = document.getElementById('notify-clear');
    var sid = window.__SID__;
    if (!root || !trigger || !sid) return;

    var socket = null;
    var retry = 0;
    var stopped = false;
    var unread = 0;
    var items = [];
    var MAX = 30;

    (function adopt() {
        var nodes = list ? list.querySelectorAll('li') : [];
        for (var i = 0; i < nodes.length; i++) {
            var li = nodes[i];
            var title = li.querySelector('.title');
            var metas = li.querySelectorAll('.meta');
            var read = !/(^|\s)unread(\s|$)/.test(li.className);
            items.push({
                title: title ? title.textContent : '',
                meta: metas.length ? metas[0].textContent : '',
                id: Number(li.getAttribute('data-id')) || null,
                at: li.getAttribute('data-at'),
                read: read,
            });
            if (!read) unread += 1;
        }
    }());

    function endpoint() {
        var scheme = location.protocol === 'https:' ? 'wss://' : 'ws://';
        return scheme + location.host + '/ws';
    }

    function clock(value) {
        var d = new Date(value || Date.now());
        var now = new Date();
        var hh = d.getHours();
        var mm = d.getMinutes();
        var t = (hh < 10 ? '0' + hh : hh) + ':' + (mm < 10 ? '0' + mm : mm);
        if (d.toDateString() !== now.toDateString()) {
            return (d.getMonth() + 1) + '/' + d.getDate() + ' ' + t;
        }
        return t;
    }

    function describe(payload) {
        if (!payload) return { title: '收到一条通知', meta: '' };
        if (payload.kind === 'record') {
            return {
                title: '题目 ' + payload.pid + ' 的提交 #' + payload.rid,
                meta: payload.status || '',
            };
        }
        if (payload.kind === 'notice') {
            return { title: payload.title || '站点公告', meta: payload.content || '' };
        }
        return { title: '收到一条通知', meta: '' };
    }

    function paint() {
        if (unread > 0) {
            dot.hidden = false;
            dot.textContent = unread > 9 ? '9+' : String(unread);
            dot.setAttribute('data-count', String(unread));
        } else {
            dot.hidden = true;
            dot.textContent = '';
            dot.setAttribute('data-count', '0');
        }
        clear.disabled = items.every(function (i) { return i.read; });
        empty.hidden = items.length > 0;
    }

    function row(item) {
        var li = document.createElement('li');
        if (!item.read) li.className = 'unread';
        var body = document.createElement('div');
        body.className = 'body';
        var title = document.createElement('div');
        title.className = 'title';
        title.textContent = item.title;
        body.appendChild(title);
        if (item.meta) {
            var meta = document.createElement('div');
            meta.className = 'meta';
            meta.textContent = item.meta;
            body.appendChild(meta);
        }
        var time = document.createElement('div');
        time.className = 'meta';
        time.textContent = clock(item.at);
        body.appendChild(time);
        li.appendChild(body);
        return li;
    }

    function render() {
        list.textContent = '';
        for (var i = 0; i < items.length; i++) list.appendChild(row(items[i]));
        paint();
    }

    function receive(payload) {
        var d = describe(payload);
        items.unshift({
            title: d.title,
            meta: d.meta,
            id: payload && payload.id ? Number(payload.id) : null,
            at: payload && payload.at,
            read: !panel.hidden,
        });
        if (items.length > MAX) items.length = MAX;
        if (panel.hidden) unread += 1;
        render();
    }

    function markRead() {
        var ids = [];
        for (var i = 0; i < items.length; i++) {
            if (items[i].id && !items[i].persisted) ids.push(items[i].id);
        }
        if (!ids.length) return;
        for (var j = 0; j < items.length; j++) {
            if (ids.indexOf(items[j].id) !== -1) items[j].persisted = true;
        }
        try {
            fetch('/api/notifications/read', {
                method: 'POST',
                headers: { 'content-type': 'application/json' },
                credentials: 'same-origin',
                body: JSON.stringify({ ids: ids }),
            });
        } catch (e) {
        }
    }

    function openPanel() {
        panel.hidden = false;
        trigger.setAttribute('aria-expanded', 'true');
        unread = 0;
        for (var i = 0; i < items.length; i++) items[i].read = true;
        render();
        markRead();
    }

    function closePanel() {
        panel.hidden = true;
        trigger.setAttribute('aria-expanded', 'false');
    }

    function send(frame) {
        if (socket && socket.readyState === 1) socket.send(JSON.stringify(frame));
    }

    function connect() {
        socket = new WebSocket(endpoint());

        socket.onopen = function () {
            retry = 0;
            send({ operation: 'subscribe', credential: sid, channels: ['inbox', 'broadcast'] });
        };

        socket.onmessage = function (event) {
            var frame;
            try {
                frame = JSON.parse(event.data);
            } catch (e) {
                return;
            }
            if (!frame || typeof frame !== 'object') return;
            if (frame.operation === 'verify') {
                if (!frame.accept || !frame.accept.length) {
                    stopped = true;
                    if (socket) socket.close();
                }
                return;
            }
            if (frame.operation === 'message' && frame.payload) receive(frame.payload);
        };

        socket.onclose = function () {
            socket = null;
            if (stopped) return;
            retry = Math.min(retry + 1, 6);
            setTimeout(connect, retry * 2000);
        };
    }

    trigger.addEventListener('click', function (event) {
        event.preventDefault();
        event.stopPropagation();
        if (panel.hidden) openPanel();
        else closePanel();
    });

    clear.addEventListener('click', function (event) {
        event.stopPropagation();
        unread = 0;
        for (var i = 0; i < items.length; i++) items[i].read = true;
        render();
        markRead();
    });

    panel.addEventListener('click', function (event) {
        event.stopPropagation();
    });

    document.addEventListener('click', function () {
        if (!panel.hidden) closePanel();
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape' && !panel.hidden) {
            closePanel();
            trigger.focus();
        }
    });

    paint();
    connect();
}());
