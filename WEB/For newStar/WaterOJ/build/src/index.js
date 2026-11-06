'use strict';
const http = require('http');
const config = require('./config');
const db = require('./db');
const { seedIfEmpty } = require('./seed');
const app = require('./app');
const ws = require('./ws');

async function main() {
    await seedIfEmpty();

    const server = http.createServer(app);
    ws.attach(server);

    server.listen(config.port, () => {
        console.log(`[wateroj] web listening on :${config.port}`);
    });
}

main().catch((e) => {
    console.error(e);
    process.exit(1);
});
