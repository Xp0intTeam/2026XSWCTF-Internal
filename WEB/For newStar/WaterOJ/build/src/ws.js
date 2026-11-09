'use strict';
const { WebSocketServer } = require('ws');
const db = require('./db');

const INBOX = 'inbox';

const listeners = new Map();

function track(ws, channel) {
    if (!listeners.has(channel)) listeners.set(channel, new Set());
    listeners.get(channel).add(ws);
}

function untrack(ws, channel) {
    const set = listeners.get(channel);
    if (!set) return;
    set.delete(ws);
    if (!set.size) listeners.delete(channel);
}

function publish(channel, payload) {
    const set = listeners.get(channel);
    if (!set || !set.size) return 0;
    const frame = JSON.stringify({ operation: 'message', channel, payload });
    let sent = 0;
    for (const ws of set) {
        if (ws.readyState !== 1) continue;
        try {
            ws.send(frame);
            sent += 1;
        } catch (e) {
            untrack(ws, channel);
        }
    }
    return sent;
}

function resolveChannel(channel, user) {
    if (typeof channel !== 'string') return null;
    if (channel === INBOX) {
        if (!user || !user.hasProfile) return null;
        return `${INBOX}:${user._id}`;
    }
    if (channel === 'broadcast') return 'broadcast:announcements';
    return null;
}

async function subscribe(ws, payload, subs) {
    const accept = [];
    const reject = [];

    const session = payload.credential
        ? await db.tokens.findOne({ _id: payload.credential, tokenType: 0 })
        : null;

    const user = session ? await db.users.findOne({ _id: session.uid }) : null;

    for (const channel of payload.channels || []) {
        const resolved = resolveChannel(channel, user);
        if (resolved) {
            subs.add(resolved);
            track(ws, resolved);
            accept.push(resolved);
        } else {
            reject.push(channel);
        }
    }

    if (payload.operation === 'resume') return;
    ws.send(JSON.stringify({
        operation: 'verify',
        accept,
        reject,
        request_id: payload.request_id,
    }));
}

function attach(server) {
    const wss = new WebSocketServer({ server, path: '/ws' });

    wss.on('connection', (ws) => {
        const subs = new Set();
        ws.on('message', async (raw) => {
            let payload;
            try {
                payload = JSON.parse(raw.toString());
            } catch {
                return;
            }
            try {
                if (payload.operation === 'subscribe' || payload.operation === 'resume') {
                    await subscribe(ws, payload, subs);
                } else if (payload.operation === 'unsubscribe') {
                    for (const channel of payload.channels || []) {
                        subs.delete(channel);
                        untrack(ws, channel);
                    }
                }
            } catch (e) {
                console.error('[ws] subscribe failed: %s', e.message);
            }
        });
        ws.on('close', () => {
            for (const channel of subs) untrack(ws, channel);
            subs.clear();
        });
    });

    return wss;
}

module.exports = { attach, publish };
