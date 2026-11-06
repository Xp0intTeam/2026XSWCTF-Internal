'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const db = require('./db');
const config = require('./config');

const OBJECTS = path.join(config.storeDir, 'objects');
fs.mkdirSync(OBJECTS, { recursive: true });
fs.mkdirSync(path.join(config.storeDir, 'assets'), { recursive: true });

const objectId = (ext) => crypto.randomBytes(12).toString('hex') + ext;

function hashFile(file) {
    return new Promise((resolve, reject) => {
        const hash = crypto.createHash('sha256');
        fs.createReadStream(file)
            .on('data', (chunk) => hash.update(chunk))
            .on('end', () => resolve(hash.digest('hex')))
            .on('error', reject);
    });
}

async function put(key, source) {
    await del(key);
    const object = objectId(path.extname(key).toLowerCase());
    const target = path.join(OBJECTS, object);
    const tmp = `${target}.part`;

    if (typeof source === 'string') fs.copyFileSync(source, tmp);
    else if (Buffer.isBuffer(source)) fs.writeFileSync(tmp, source);
    else {
        await new Promise((resolve, reject) => {
            const out = fs.createWriteStream(tmp);
            source.pipe(out);
            out.on('finish', resolve);
            out.on('error', reject);
        });
    }
    fs.renameSync(tmp, target);

    const stat = fs.statSync(target);
    const hash = await hashFile(target);
    await db.storage.insertOne({
        path: key, object, size: stat.size, hash, createdAt: new Date(),
    });
    return { key, size: stat.size, hash };
}

async function del(key) {
    const doc = await db.storage.findOneAndDelete({ path: key });
    if (doc && doc.object) fs.rmSync(path.join(OBJECTS, doc.object), { force: true });
}

async function get(key) {
    const doc = await db.storage.findOne({ path: key });
    if (!doc) return null;
    const file = path.join(OBJECTS, doc.object);
    if (!fs.existsSync(file)) return null;
    return fs.createReadStream(file);
}

async function meta(key) {
    const doc = await db.storage.findOne({ path: key });
    if (!doc) return null;
    return { size: doc.size, lastModified: doc.createdAt };
}

module.exports = { put, del, get, meta, OBJECTS };
