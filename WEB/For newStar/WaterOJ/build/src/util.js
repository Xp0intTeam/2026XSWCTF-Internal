'use strict';
const crypto = require('crypto');
const sanitize = require('sanitize-filename');

const HEX = '0123456789abcdef';

function randomToken(len = 16) {
    const buf = crypto.randomBytes(len);
    let out = '';
    for (let i = 0; i < len; i++) out += HEX[buf[i] & 15];
    return out;
}

function hashPassword(password, salt) {
    return crypto.createHash('sha256').update(`${salt}:${password}`).digest('hex');
}

function digest(...parts) {
    return crypto.createHash('md5').update(parts.join('\u0000')).digest('hex');
}

const FILENAME_RE = /^[^\\/?#~!|*]{1,255}$/;

function validFilename(value) {
    if (typeof value !== 'string') return null;
    const name = value.trim();
    if (!FILENAME_RE.test(name)) return null;
    if (sanitize(name) !== name) return null;
    return name;
}

function escapeHtml(str) {
    return String(str ?? '').replace(/[&<>"']/g, (c) => (
        { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
    ));
}

module.exports = {
    randomToken, hashPassword, digest, validFilename, escapeHtml, FILENAME_RE,
};
