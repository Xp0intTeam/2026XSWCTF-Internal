'use strict';
const db = require('./db');

function readCookie(req, name) {
    const raw = req.headers.cookie;
    if (!raw) return undefined;
    for (const part of raw.split(';')) {
        const idx = part.indexOf('=');
        if (idx < 0) continue;
        if (part.slice(0, idx).trim() === name) {
            return decodeURIComponent(part.slice(idx + 1).trim());
        }
    }
    return undefined;
}

async function resolveUser(req) {
    const header = req.headers.authorization;
    const sid = header ? header.split(' ')[1] : readCookie(req, 'sid') || req.query.sid;
    if (!sid) return null;
    const token = await db.tokens.findOne({ _id: sid, tokenType: 0 });
    if (!token) return null;
    if (token.expireAt && new Date(token.expireAt).getTime() < Date.now()) return null;
    return await db.users.findOne({ _id: token.uid });
}

function sessionCookie(token, maxAgeSeconds) {
    return `sid=${token}; Path=/; Max-Age=${maxAgeSeconds}; SameSite=Lax`;
}

module.exports = { resolveUser, readCookie, sessionCookie };
