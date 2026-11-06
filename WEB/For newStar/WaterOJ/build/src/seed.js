'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const db = require('./db');
const store = require('./store');
const config = require('./config');
const { randomToken, hashPassword } = require('./util');

const USERS = [
    { _id: 3, uname: 'lixiaoyu', note: '2023 级' },
    { _id: 4, uname: 'chenhao', note: '2023 级' },
    { _id: 5, uname: 'wangfang', note: '2024 级' },
    { _id: 6, uname: 'zhaolei', note: '2024 级' },
];

const PROBLEMS = [
    {
        _id: 1001,
        title: 'A + B',
        timeLimitMs: 1000,
        memoryLimitMb: 256,
        content: '<p>输入两个整数 <code>a</code> 和 <code>b</code>，输出它们的和。</p>'
            + '<p>数据范围：<code>0 &lt;= a, b &lt;= 10^9</code></p>'
            + '<h3>输入格式</h3><p>一行两个整数。</p>'
            + '<h3>输出格式</h3><p>一行一个整数。</p>',
        cases: [
            ['1 2\n', '3\n'],
            ['100 200\n', '300\n'],
        ],
    },
    {
        _id: 1002,
        title: '区间求和',
        timeLimitMs: 2000,
        memoryLimitMb: 256,
        content: '<p>给定长度为 <code>n</code> 的序列，回答 <code>m</code> 次区间和询问。</p>'
            + '<p><img src="/assets/query-range.svg" alt="区间示意" style="max-width:360px"></p>'
            + '<h3>输入格式</h3><p><code>n m</code>，随后一行 <code>n</code> 个整数，接着 <code>m</code> 行每行 <code>l r</code>。</p>',
        cases: [['5 2\n1 2 3 4 5\n1 3\n2 5\n', '6\n14\n']],
    },
    {
        _id: 1003,
        title: '最长上升子序列',
        timeLimitMs: 3000,
        memoryLimitMb: 512,
        content: '<p>求序列的最长严格上升子序列长度，<code>n &lt;= 10^5</code>。</p>',
        cases: [['6\n1 7 2 8 3 4\n', '3\n']],
    },
];

async function seedIfEmpty() {
    if (await db.users.countDocuments() > 0) return;

    console.log('[seed] initialising database');

    const adminPassword = process.env.ADMIN_PASSWORD || randomToken(12);
    const adminSalt = randomToken(8);
    await db.users.insertOne({
        _id: 1,
        uname: 'admin',
        salt: adminSalt,
        pass: hashPassword(adminPassword, adminSalt),
        isAdmin: true,
        isJudge: false,
        hasProfile: true,
        regat: new Date('2023-09-01T02:10:00Z'),
    });

    const judgeSalt = randomToken(8);
    await db.users.insertOne({
        _id: 2,
        uname: 'judge',
        salt: judgeSalt,
        pass: hashPassword(randomToken(16), judgeSalt),
        isAdmin: false,
        isJudge: true,
        hasProfile: true,
        regat: new Date('2023-09-01T02:11:00Z'),
    });

    for (const u of USERS) {
        const salt = randomToken(8);
        await db.users.insertOne({
            ...u,
            salt,
            pass: hashPassword(randomToken(12), salt),
            isAdmin: false,
            isJudge: false,
            hasProfile: true,
            regat: new Date('2024-03-05T08:00:00Z'),
        });
    }

    const sessionFor = async (uid, days) => {
        const token = randomToken(16);
        await db.tokens.insertOne({
            _id: token,
            uid,
            tokenType: 0,
            createAt: new Date(Date.now() - Math.floor(Math.random() * 6) * 3600 * 1000),
            expireAt: new Date(Date.now() + days * 86400 * 1000),
        });
        return token;
    };

    await sessionFor(3, 30);
    await db.tokens.insertOne({
        _id: randomToken(20), uid: 4, tokenType: 5, expireAt: new Date(Date.now() + 3600 * 1000),
    });
    await sessionFor(5, 30);
    await sessionFor(4, 30);
    await sessionFor(6, 30);
    const judgeToken = await sessionFor(2, 365);
    const adminToken = await sessionFor(1, 30);

    await db.settings.insertOne({ _id: 'judge.secret', value: randomToken(24) });
    await db.settings.insertOne({ _id: 'judge.token', value: judgeToken });

    fs.writeFileSync(path.join(config.storeDir, 'assets', 'query-range.svg'), Buffer.from(
        '<svg xmlns="http://www.w3.org/2000/svg" width="360" height="90">'
        + '<rect x="10" y="34" width="70" height="24" fill="#cfe0f0" stroke="#5b8db8"/>'
        + '<rect x="80" y="34" width="70" height="24" fill="#eef3f8" stroke="#9bb4c9"/>'
        + '<rect x="150" y="34" width="70" height="24" fill="#cfe0f0" stroke="#5b8db8"/>'
        + '<text x="18" y="26" font-size="12" fill="#5b6b7a">a[1]</text>'
        + '<text x="88" y="26" font-size="12" fill="#5b6b7a">a[2]</text>'
        + '<text x="158" y="26" font-size="12" fill="#5b6b7a">a[3]</text>'
        + '<text x="240" y="50" font-size="13" fill="#3a5670">sum(1,3) / sum(2,5)</text>'
        + '</svg>',
    ));

    for (const p of PROBLEMS) {
        const data = [];
        for (let i = 0; i < p.cases.length; i++) {
            const n = i + 1;
            for (const [suffix, body] of [['in', p.cases[i][0]], ['out', p.cases[i][1]]]) {
                const name = `${n}.${suffix}`;
                const key = `problem/${p._id}/testdata/${name}`;
                const { size, hash } = await store.put(key, Buffer.from(body));
                data.push({ name, size, etag: hash });
            }
        }
        await db.problems.insertOne({
            _id: p._id,
            title: p.title,
            content: p.content,
            timeLimitMs: p.timeLimitMs,
            memoryLimitMb: p.memoryLimitMb,
            data,
            nSubmit: 0,
            nAccept: 0,
        });
    }

    await db.notices.insertOne({
        _id: 1,
        title: '2024 秋季学期练习题已开放',
        content: '题目 1001 - 1003 已上线，评测机为共享资源，请勿在短时间内重复提交。',
        createAt: new Date('2024-09-16T01:00:00Z'),
    });
    await db.notices.insertOne({
        _id: 2,
        title: '评测机数据目录维护',
        content: '每周日 03:00 清理长时间未使用的评测缓存，届时提交可能出现延迟。',
        createAt: new Date('2024-09-22T14:30:00Z'),
    });

    await db.notifications.insertOne({
        uid: 1,
        title: '欢迎使用 WaterOJ 管理后台',
        meta: '题目 1001 - 1003 的测试数据可以在「管理」里更新，更新后评测机会自动同步。',
        at: new Date('2024-09-16T01:05:00Z'),
        read: false,
    });

    db.flush();
    if (process.env.NODE_ENV !== 'production') {
        fs.writeFileSync(
            path.join(os.tmpdir(), 'wateroj-bootstrap.txt'),
            `admin: admin / ${adminPassword}\nadmin session: ${adminToken}\njudge token: ${judgeToken}\n`,
            { mode: 0o600 },
        );
        console.log('[seed] done (bootstrap credentials in $TMPDIR/wateroj-bootstrap.txt)');
    } else {
        console.log('[seed] done');
    }
}

module.exports = { seedIfEmpty };
