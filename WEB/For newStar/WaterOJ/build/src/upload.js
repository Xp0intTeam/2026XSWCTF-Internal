'use strict';
const { formidable } = require('formidable');
const { firstValues } = require('formidable/src/helpers/firstValues.js');

async function parseMultipart(req) {
    let accepted = false;
    const form = formidable({
        maxFileSize: 32 * 1024 * 1024,
        maxFields: 32,
        filter: ({ name }) => {
            if (name !== 'file' || accepted) return false;
            accepted = true;
            return true;
        },
    });
    const [fields, files] = await form.parse(req);
    const picked = files.file;
    const file = Array.isArray(picked) ? picked[0] : picked;
    return {
        form: firstValues(form, fields),
        file: file
            ? {
                field: 'file',
                originalFilename: file.originalFilename || '',
                mimeType: file.mimetype,
                path: file.filepath,
            }
            : null,
    };
}

function middleware() {
    return async (req, res, next) => {
        if (!/^multipart\/form-data/i.test(req.headers['content-type'] || '')) {
            return res.status(400).json({ error: 'expected multipart/form-data' });
        }
        try {
            const { form, file } = await parseMultipart(req);
            req.form = form;
            req.upload = file;
            return next();
        } catch (e) {
            console.error('[upload] %s', e.message);
            const tooLarge = e.httpCode === 413;
            return res.status(tooLarge ? 413 : 400).json({ error: tooLarge ? 'upload too large' : 'malformed upload' });
        }
    };
}

module.exports = { middleware, parseMultipart };