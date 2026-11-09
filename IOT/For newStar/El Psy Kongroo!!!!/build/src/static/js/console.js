/**
 * console.js — 研究所管理控制台前端
 * build 2010.07.28 by 桥田至 (Super Haker)
 * ============================================================
 *  TODO(至): 上线前一定要删掉调试后门!! (萌郁说要留给"FB"用的)
 *
 *    调试接口「Shining Finger」:
 *      GET /api/v1/shining_finger?file=<路径>
 *      白名单: /opt/future_gadget/**  和  /etc/config/**
 *      (其它路径会弹回, 别问我为什么, 问就是收束)
 *
 *  TODO(至): 管理密码的事别来问我。问真由理, 她也不会说的。
 *
 *  D-MAIL 接口: POST /api/v1/dmail/send {"to","text","sig"}
 *    协议细节见设备上的 /opt/dmaild/README.txt
 * ============================================================
 */
"use strict";
const API = "";
async function api(path, opt) { return fetch(API + path, opt); }

// 登录
async function login(user, pass) {
  const r = await api("/login", {
    method: "POST",
    headers: {"Content-Type": "application/x-www-form-urlencoded"},
    body: "user=" + encodeURIComponent(user) + "&password=" + encodeURIComponent(pass)
  });
  return r.ok;
}

// 加热微波炉 (香蕉果冻化模块)
async function heat(seconds) {
  const r = await api("/api/v1/microwave/heat", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({seconds: seconds})
  });
  return r.json();
}

// 查询世界线变动率
async function divergence() {
  return (await api("/api/v1/divergence")).json();
}

// 发送 D-MAIL (向过去发送短信, sig算法见 /opt/dmaild/README.txt)
async function sendDmail(to, text, sig) {
  const r = await api("/api/v1/dmail/send", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({to: to, text: text, sig: sig})
  });
  return r.json();
}

/* 压缩之前的原版代码有 3000 行, 省略 —— 至 */
