'use strict';
const fs = require('fs');
const path = require('path');
const { Query } = require('mingo');
const config = require('./config');


const clone = (v) => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));

function getPath(doc, key) {
    const parts = key.split('.');
    let cur = doc;
    for (const part of parts) {
        if (cur == null) return undefined;
        cur = cur[part];
    }
    return cur;
}

function setPath(doc, key, value) {
    const parts = key.split('.');
    let cur = doc;
    for (let i = 0; i < parts.length - 1; i++) {
        const part = parts[i];
        if (cur[part] == null || typeof cur[part] !== 'object') cur[part] = {};
        cur = cur[part];
    }
    cur[parts[parts.length - 1]] = value;
}

function matches(doc, query) {
    if (!query || !Object.keys(query).length) return true;
    try {
        return new Query(query).test(doc);
    } catch {
        return false;
    }
}

class Cursor {
    constructor(docs) {
        this.docs = docs;
    }

    sort(spec) {
        const keys = Object.entries(spec || {});
        this.docs.sort((a, b) => {
            for (const [key, dir] of keys) {
                const av = getPath(a, key);
                const bv = getPath(b, key);
                if (av === bv) continue;
                if (av == null) return -1 * dir;
                if (bv == null) return 1 * dir;
                return (av < bv ? -1 : 1) * dir;
            }
            return 0;
        });
        return this;
    }

    limit(n) {
        if (n) this.docs = this.docs.slice(0, n);
        return this;
    }

    async toArray() {
        return this.docs.map(clone);
    }
}

class Collection {
    constructor(db, name) {
        this.db = db;
        this.name = name;
    }

    get docs() {
        if (!this.db.data[this.name]) this.db.data[this.name] = [];
        return this.db.data[this.name];
    }

    nextId() {
        this.db.data.__seq = (this.db.data.__seq || 0) + 1;
        return this.db.data.__seq;
    }

    find(query = {}) {
        return new Cursor(this.docs.filter((d) => matches(d, query)));
    }

    async findOne(query = {}) {
        const found = this.docs.find((d) => matches(d, query));
        return found ? clone(found) : null;
    }

    async insertOne(doc) {
        const stored = clone(doc);
        if (stored._id === undefined) stored._id = this.nextId();
        if (this.docs.some((d) => d._id === stored._id)) {
            const err = new Error(`E11000 duplicate key: ${this.name}._id`);
            err.code = 11000;
            throw err;
        }
        this.docs.push(stored);
        this.db.save();
        return { insertedId: stored._id };
    }

    async updateOne(filter, update, options = {}) {
        let doc = this.docs.find((d) => matches(d, filter));
        if (!doc) {
            if (!options.upsert) return { matchedCount: 0, modifiedCount: 0 };
            doc = {};
            for (const [key, value] of Object.entries(filter)) {
                if (key.startsWith('$')) continue;
                if (value && typeof value === 'object') continue;
                setPath(doc, key, value);
            }
            this.docs.push(doc);
        }
        applyUpdate(doc, update);
        this.db.save();
        return { matchedCount: 1, modifiedCount: 1 };
    }

    async updateMany(filter, update) {
        const hits = this.docs.filter((d) => matches(d, filter));
        for (const doc of hits) applyUpdate(doc, update);
        if (hits.length) this.db.save();
        return { matchedCount: hits.length, modifiedCount: hits.length };
    }

    async findOneAndUpdate(filter, update, options = {}) {
        const doc = this.docs.find((d) => matches(d, filter));
        if (!doc) return null;
        const before = clone(doc);
        applyUpdate(doc, update);
        this.db.save();
        return options.returnDocument === 'after' ? clone(doc) : before;
    }

    async findOneAndDelete(filter) {
        const idx = this.docs.findIndex((d) => matches(d, filter));
        if (idx < 0) return null;
        const [doc] = this.docs.splice(idx, 1);
        this.db.save();
        return clone(doc);
    }

    async deleteOne(filter) {
        const idx = this.docs.findIndex((d) => matches(d, filter));
        if (idx < 0) return { deletedCount: 0 };
        this.docs.splice(idx, 1);
        this.db.save();
        return { deletedCount: 1 };
    }

    async countDocuments(filter = {}) {
        return this.docs.filter((d) => matches(d, filter)).length;
    }
}

function applyUpdate(doc, update) {
    if (!update || typeof update !== 'object') return;
    for (const [op, fields] of Object.entries(update)) {
        if (op === '$set') {
            for (const [key, value] of Object.entries(fields)) setPath(doc, key, clone(value));
        } else if (op === '$unset') {
            for (const key of Object.keys(fields)) setPath(doc, key, undefined);
        } else if (op === '$inc') {
            for (const [key, value] of Object.entries(fields)) {
                setPath(doc, key, (getPath(doc, key) || 0) + value);
            }
        } else if (op === '$push') {
            for (const [key, value] of Object.entries(fields)) {
                const arr = getPath(doc, key);
                if (Array.isArray(arr)) arr.push(clone(value));
                else setPath(doc, key, [clone(value)]);
            }
        } else if (op === '$pull') {
            for (const [key, value] of Object.entries(fields)) {
                const arr = getPath(doc, key);
                if (Array.isArray(arr)) {
                    setPath(doc, key, arr.filter((i) => JSON.stringify(i) !== JSON.stringify(value)));
                }
            }
        }
    }
}

class Database {
    constructor(file) {
        this.file = file;
        this.data = {};
        this.timer = null;
        this.load();
    }

    load() {
        try {
            this.data = JSON.parse(fs.readFileSync(this.file, 'utf8'));
        } catch {
            this.data = {};
        }
    }

    save() {
        if (this.timer) return;
        this.timer = setTimeout(() => {
            this.timer = null;
            this.flush();
        }, 25);
    }

    flush() {
        const tmp = `${this.file}.tmp`;
        fs.mkdirSync(path.dirname(this.file), { recursive: true });
        fs.writeFileSync(tmp, JSON.stringify(this.data));
        fs.renameSync(tmp, this.file);
    }

    collection(name) {
        return new Collection(this, name);
    }
}

const db = new Database(config.dbFile);

db.users = db.collection('users');
db.tokens = db.collection('tokens');
db.problems = db.collection('problems');
db.storage = db.collection('storage');
db.tasks = db.collection('tasks');
db.records = db.collection('records');
db.settings = db.collection('settings');
db.notices = db.collection('notices');
db.notifications = db.collection('notifications');

process.on('exit', () => db.flush());
process.on('SIGTERM', () => { db.flush(); process.exit(0); });
process.on('SIGINT', () => { db.flush(); process.exit(0); });

module.exports = db;
