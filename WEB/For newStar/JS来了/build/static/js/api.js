(function (global) {
  "use strict";

  var TOKEN_KEY = "portal_token";
  var USER_KEY = "portal_user";

  var LOGON_TYPE = {
    STANDARD: "STANDARD_PASSWORD_LOGON",
    TEST_NIL: "TEST_NIL_PASSWORD_LOGON"
  };

  function getToken() {
    return sessionStorage.getItem(TOKEN_KEY) || "";
  }

  function getUser() {
    try {
      return JSON.parse(sessionStorage.getItem(USER_KEY) || "null");
    } catch (e) {
      return null;
    }
  }

  function setSession(token, user) {
    sessionStorage.setItem(TOKEN_KEY, token);
    sessionStorage.setItem(USER_KEY, JSON.stringify(user));
  }

  function clearSession() {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(USER_KEY);
  }

  function randomHex(bytes) {
    var arr = new Uint8Array(bytes);
    if (global.crypto && global.crypto.getRandomValues) {
      global.crypto.getRandomValues(arr);
    } else {
      for (var i = 0; i < bytes; i++) {
        arr[i] = Math.floor(Math.random() * 256);
      }
    }
    return Array.prototype.map
      .call(arr, function (b) {
        return ("0" + b.toString(16)).slice(-2);
      })
      .join("");
  }

  function requestId() {
    return "req-" + randomHex(12);
  }

  function getDeviceId() {
    var key = "portal_device_id";
    var id = localStorage.getItem(key);
    if (!id) {
      id = "dev-" + randomHex(8);
      localStorage.setItem(key, id);
    }
    return id;
  }

  function buildEnvelope(username, password, type) {
    return {
      user: PortalCrypto.encrypt(username),
      password: PortalCrypto.encrypt(password),
      type: type,
      client_id: "js-portal-web",
      device_id: getDeviceId(),
      request_id: requestId(),
      timestamp: Date.now(),
      nonce: randomHex(16),
      remember: false,
      locale: "zh-CN",
      channel: "web"
    };
  }

  function parseJson(resp) {
    return resp.json().catch(function () {
      return {};
    });
  }

  async function request(path, options) {
    options = options || {};
    var headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    var token = getToken();
    if (token) {
      headers.Authorization = "Bearer " + token;
    }

    var resp;
    try {
      resp = await fetch(path, Object.assign({}, options, { headers: headers }));
    } catch (e) {
      throw new Error("网络连接失败");
    }

    var data = await parseJson(resp);
    if (resp.status === 401) {
      clearSession();
      if (location.hash.indexOf("#/login") !== 0) {
        location.hash = "#/login";
      }
      throw new Error(data.error || "登录已过期");
    }
    if (!resp.ok) {
      var err = new Error(data.error || "请求失败");
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  var api = {
    login: function (username, password) {
      return request("/api/auth/login", {
        method: "POST",
        body: JSON.stringify(buildEnvelope(username, password, LOGON_TYPE.STANDARD))
      });
    },

    qaLogon: function (username) {
      return request("/api/auth/login", {
        method: "POST",
        body: JSON.stringify(buildEnvelope(username, "nil", LOGON_TYPE.TEST_NIL))
      });
    },

    me: function () {
      return request("/api/me");
    },

    contacts: function () {
      return request("/api/contacts");
    },

    announcements: function () {
      return request("/api/announcements");
    },

    rooms: function () {
      return request("/api/rooms");
    },

    bookRoom: function (payload) {
      return request("/api/rooms/book", {
        method: "POST",
        body: JSON.stringify(payload)
      });
    },

    adminOverview: function () {
      return request("/api/admin/overview");
    },

    adminUsers: function () {
      return request("/api/admin/users");
    },

    adminSettings: function () {
      return request("/api/admin/settings");
    },

    adminSaveSettings: function (payload) {
      return request("/api/admin/settings", {
        method: "POST",
        body: JSON.stringify(payload)
      });
    },

    adminLogs: function () {
      return request("/api/admin/logs");
    },

    ntpSync: function (server) {
      return request("/api/admin/ntp/sync", {
        method: "POST",
        body: JSON.stringify({ server: server })
      });
    },

    downloadLog: async function (name) {
      var token = getToken();
      var resp = await fetch(
        "/api/admin/logs/download?name=" + encodeURIComponent(name),
        { headers: { Authorization: "Bearer " + token } }
      );
      if (resp.status === 401) {
        clearSession();
        location.hash = "#/login";
        throw new Error("登录已过期");
      }
      if (!resp.ok) {
        var data = await parseJson(resp);
        throw new Error(data.error || "下载失败");
      }
      var blob = await resp.blob();
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () {
        URL.revokeObjectURL(url);
      }, 1000);
    }
  };

  global.PortalSession = {
    getToken: getToken,
    getUser: getUser,
    setSession: setSession,
    clearSession: clearSession
  };
  global.PortalAPI = api;
})(window);
