'use strict';
const { escapeHtml } = require('./util');
const config = require('./config');

const CSS = `
*{box-sizing:border-box}
body{margin:0;font:14px/1.6 -apple-system,"Segoe UI",Roboto,"Helvetica Neue",sans-serif;color:#222;background:#f6f7f9}
a{color:#1a6fb5;text-decoration:none}a:hover{text-decoration:underline}
header{background:#2b3a4a;color:#fff;padding:0 20px;display:flex;align-items:center;height:48px}
header .brand{display:flex;align-items:center;font-weight:600;font-size:15px;margin-right:24px}
header .brand .mark{font-size:18px;line-height:1;margin-right:6px}
header a{color:#cfd8e3;margin-right:16px}
header .spacer{flex:1}
main{max-width:920px;margin:24px auto;padding:0 20px}
.card{background:#fff;border:1px solid #e2e6ea;border-radius:6px;padding:18px 20px;margin-bottom:16px}
h1{font-size:20px;margin:0 0 16px}h2{font-size:16px;margin:0 0 12px}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #eef1f4}
th{color:#6b7785;font-weight:500;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
input[type=text],input[type=password],textarea,select{width:100%;padding:7px 9px;border:1px solid #ccd3da;border-radius:4px;font:inherit}
textarea{min-height:180px;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:13px}
.seg{display:inline-flex;border:1px solid #ccd3da;border-radius:4px;overflow:hidden;background:#fff}
.seg input{position:absolute;opacity:0;pointer-events:none}
.seg label{padding:6px 14px;font-size:13px;color:#4a5763;cursor:pointer;user-select:none;border-right:1px solid #e4e9ee;transition:background .12s,color .12s}
.seg label:last-of-type{border-right:0}
.seg label:hover{background:#f2f6fa}
.seg input:checked + label{background:#1a6fb5;color:#fff}
.seg input:focus-visible + label{outline:2px solid #7aa7d0;outline-offset:-2px}
button{background:#1a6fb5;color:#fff;border:0;border-radius:4px;padding:8px 16px;font:inherit;cursor:pointer}
button:hover{background:#155a94}
.muted{color:#6b7785}
.tag{display:inline-block;background:#eef3f8;color:#3a5670;border-radius:3px;padding:1px 7px;font-size:12px}
.err{background:#fdeceb;border:1px solid #f5c2c0;color:#9b2c24;padding:10px 12px;border-radius:4px;margin-bottom:14px}
code{font-family:ui-monospace,Menlo,Consolas,monospace;background:#f4f6f8;padding:1px 5px;border-radius:3px}
header .user{display:flex;align-items:center;gap:12px}
header .uname{color:#e6edf5;font-size:13px;max-width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
header form{margin:0}
header .linkish{background:transparent;color:#cfd8e3;padding:0;font:inherit}
header .linkish:hover{color:#fff}
.notify{position:relative;display:flex;align-items:center}
.notify .trigger{display:inline-flex;align-items:center;gap:6px;height:28px;padding:0 10px;border-radius:4px;border:0;background:transparent;color:#cfd8e3;cursor:pointer;font:inherit;font-size:13px;line-height:1}
.notify .trigger:hover{background:#3a4d61;color:#fff}
.notify .trigger:focus-visible{outline:2px solid #7aa7d0;outline-offset:1px}
.notify .trigger .dot{min-width:16px;height:16px;padding:0 4px;border-radius:8px;background:#d9534f;color:#fff;font-size:11px;line-height:16px;text-align:center;font-weight:500}
.notify .panel{position:absolute;right:0;top:34px;z-index:20;width:320px;background:#fff;color:#222;border:1px solid #d8dee5;border-radius:6px;box-shadow:0 10px 26px rgba(20,30,40,.18);overflow:hidden}
.notify .panel[hidden]{display:none}
.notify .panel .head{display:flex;align-items:center;justify-content:space-between;padding:10px 12px;border-bottom:1px solid #eef1f4}
.notify .panel .head strong{font-size:13px}
.notify .panel .head button{background:transparent;color:#1a6fb5;padding:0;font-size:12px}
.notify .panel .head button[disabled]{color:#a8b2bd;cursor:default}
.notify .panel ul{margin:0;padding:0;list-style:none;max-height:300px;overflow:auto}
.notify .panel li{display:flex;gap:8px;padding:10px 12px;border-bottom:1px solid #f2f5f8}
.notify .panel li:last-child{border-bottom:0}
.notify .panel li.unread{background:#f4f8fc}
.notify .panel li .body{flex:1;min-width:0}
.notify .panel li .title{font-size:13px;word-break:break-word}
.notify .panel li .meta{color:#8a95a1;font-size:11px;margin-top:2px}
.notify .panel .empty{padding:26px 12px;text-align:center;color:#8a95a1;font-size:13px}
@media (max-width:520px){.notify .panel{width:min(86vw,320px)}}
`;

function fmtWhen(value) {
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return '';
    const pad = (n) => (n < 10 ? `0${n}` : String(n));
    const hm = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
    const now = new Date();
    if (d.toDateString() !== now.toDateString()) return `${d.getMonth() + 1}/${d.getDate()} ${hm}`;
    return hm;
}

function layout(title, body, user) {
    const sid = JSON.stringify(user && user.sid ? user.sid : '');
    const notes = (user && user.notifications) || [];
    const unread = notes.filter((n) => !n.read).length;
    const noteList = notes.map((n) => `
        <li${n.read ? '' : ' class="unread"'} data-id="${escapeHtml(String(n._id))}" data-at="${escapeHtml(String(n.at || ''))}">
          <div class="body">
            <div class="title">${escapeHtml(n.title)}</div>
            ${n.meta ? `<div class="meta">${escapeHtml(n.meta)}</div>` : ''}
            <div class="meta">${escapeHtml(fmtWhen(n.at))}</div>
          </div>
        </li>`).join('');
    return `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${escapeHtml(title)} - ${escapeHtml(config.siteName)}</title>
<link rel="icon" href="/static/logo.svg" type="image/svg+xml">
<style>${CSS}</style>
</head>
<body>
<header>
  <span class="brand"><span class="mark">💧</span>${escapeHtml(config.siteName)}</span>
  <a href="/">题库</a>
  <a href="/status">评测状态</a>
  ${user && user.isAdmin ? '<a href="/manage/dashboard">管理</a>' : ''}
  <span class="spacer"></span>
  ${user
        ? `<div class="user">
    <div class="notify" id="notify-root">
      <button type="button" class="trigger" id="notify-trigger" aria-haspopup="true" aria-expanded="false">通知<span class="dot" id="notify-dot"${unread ? '' : ' hidden'}>${unread > 9 ? '9+' : String(unread)}</span></button>
      <div class="panel" id="notify-panel" hidden>
        <div class="head"><strong>通知</strong><button type="button" id="notify-clear" disabled>全部已读</button></div>
        <ul id="notify-list">${noteList}</ul>
        <div class="empty" id="notify-empty"${notes.length ? ' hidden' : ''}>还没有新通知</div>
      </div>
    </div>
    <span class="uname">${escapeHtml(user.uname)}</span>
    <form method="post" action="/logout"><button class="linkish" type="submit">退出</button></form>
  </div>`
        : '<a href="/login">登录</a>&nbsp;&nbsp;<a href="/register">注册</a>'}
</header>
<main>${body}</main>
<script>window.__SID__=${sid};</script>
<script src="/static/notify.js"></script>
</body>
</html>`;
}

function login(error) {
    return layout('登录', `
<div class="card" style="max-width:380px;margin:60px auto">
  <h1>登录</h1>
  ${error ? `<div class="err">${escapeHtml(error)}</div>` : ''}
  <form method="post" action="/login">
    <p><input type="text" name="uname" placeholder="用户名" autofocus></p>
    <p><input type="password" name="password" placeholder="密码"></p>
    <p><button type="submit">登录</button></p>
  </form>
</div>`, null);
}

module.exports = { layout, login };
