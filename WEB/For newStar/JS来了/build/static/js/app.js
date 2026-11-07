(function () {
  "use strict";

  var ref = Vue.ref;
  var computed = Vue.computed;
  var onMounted = Vue.onMounted;
  var createRouter = VueRouter.createRouter;
  var createWebHashHistory = VueRouter.createWebHashHistory;
  var RouterLink = VueRouter.RouterLink;
  var RouterView = VueRouter.RouterView;
  var useRouter = VueRouter.useRouter;

  function initialsOf(name) {
    var text = String(name || "").trim();
    if (!text) return "?";
    var parts = text.split(/\s+/);
    if (parts.length >= 2) {
      return (parts[0].charAt(0) + parts[parts.length - 1].charAt(0)).toUpperCase();
    }
    return text.slice(0, 2).toUpperCase();
  }

  var Login = {
    template: `
      <div class="login-page">
        <div class="login-orbit orbit-one"></div>
        <div class="login-orbit orbit-two"></div>
        <div class="login-card">
          <div class="login-brand">
            <span class="brand-mark">JS</span>
            <div>
              <h1>JS 办公门户</h1>
              <p>统一身份认证 · 企业通讯录 · 运维管理</p>
            </div>
          </div>
          <form @submit.prevent="submit">
            <label for="login-user">账号</label>
            <input id="login-user" v-model.trim="username" autocomplete="username" placeholder="请输入工号">
            <label for="login-pass">密码</label>
            <input id="login-pass" v-model="password" type="password" autocomplete="current-password" placeholder="请输入密码">
            <p class="form-error" v-if="error">{{ error }}</p>
            <button class="btn primary block" type="submit" :disabled="loading">
              {{ loading ? "登录中..." : "登 录" }}
            </button>
          </form>
          <p class="login-foot">© 2026 JS · 仅限内部员工使用</p>
        </div>
      </div>
    `,
    setup: function () {
      var username = ref("");
      var password = ref("");
      var loading = ref(false);
      var error = ref("");
      var router = useRouter();

      async function submit() {
        error.value = "";
        if (!username.value || !password.value) {
          error.value = "请输入账号和密码";
          return;
        }
        loading.value = true;
        try {
          var data = await PortalAPI.login(username.value, password.value);
          PortalSession.setSession(data.token, data.user);
          router.push("/contacts");
        } catch (e) {
          error.value = e.message || "登录失败";
        } finally {
          loading.value = false;
        }
      }

      return {
        username: username,
        password: password,
        loading: loading,
        error: error,
        submit: submit
      };
    }
  };

  var AppShell = {
    components: { RouterLink: RouterLink, RouterView: RouterView },
    template: `
      <div class="app-shell">
        <header class="topbar">
          <div class="topbar-inner">
            <RouterLink to="/contacts" class="logo">
              <span class="logo-mark">JS</span>
              <span class="logo-text">JS 办公门户</span>
            </RouterLink>
            <nav class="main-nav">
              <RouterLink to="/announcements">公告</RouterLink>
              <RouterLink to="/contacts">通讯录</RouterLink>
              <RouterLink to="/rooms">会议室</RouterLink>
              <RouterLink to="/profile">个人中心</RouterLink>
              <RouterLink v-if="isAdmin" to="/admin">管理后台</RouterLink>
            </nav>
            <div class="user-area">
              <span class="avatar">{{ initials }}</span>
              <span class="user-name">{{ user.name }}</span>
              <span class="role-badge" :class="user.role">{{ user.role === "admin" ? "管理员" : "员工" }}</span>
              <button class="btn ghost sm" @click="logout">退出</button>
            </div>
          </div>
        </header>
        <main class="page">
          <RouterView />
        </main>
      </div>
    `,
    setup: function () {
      var user = computed(function () {
        return PortalSession.getUser() || {};
      });
      var initials = computed(function () {
        return initialsOf(user.value && user.value.name);
      });
      var isAdmin = computed(function () {
        return user.value.role === "admin";
      });
      var router = useRouter();

      function logout() {
        PortalSession.clearSession();
        router.push("/login");
      }

      return {
        user: user,
        initials: initials,
        isAdmin: isAdmin,
        logout: logout
      };
    }
  };

  var Contacts = {
    template: `
      <section>
        <div class="page-head">
          <div>
            <h2>企业通讯录</h2>
            <p class="muted">共 {{ filtered.length }} 位同事</p>
          </div>
          <input class="search" v-model.trim="keyword" placeholder="搜索姓名、工号、部门">
        </div>
        <div class="card table-card">
          <table>
            <thead>
              <tr>
                <th>姓名</th>
                <th>工号</th>
                <th>部门</th>
                <th>职位</th>
                <th>手机</th>
                <th>邮箱</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="c in filtered" :key="c.id">
                <td class="person-cell"><span class="avatar sm">{{ initialsOf(c.name) }}</span> {{ c.name }}</td>
                <td class="mono">{{ c.username }}</td>
                <td>{{ c.department }}</td>
                <td>{{ c.title }}</td>
                <td class="mono">{{ c.phone }}</td>
                <td>{{ c.email }}</td>
              </tr>
            </tbody>
          </table>
          <p class="empty" v-if="loading">正在加载通讯录...</p>
          <p class="empty" v-else-if="!filtered.length">{{ error || "没有匹配的同事" }}</p>
        </div>
      </section>
    `,
    setup: function () {
      var contacts = ref([]);
      var keyword = ref("");
      var loading = ref(true);
      var error = ref("");

      var filtered = computed(function () {
        var k = keyword.value.toLowerCase();
        if (!k) return contacts.value;
        return contacts.value.filter(function (c) {
          return [c.name, c.username, c.department, c.title, c.phone, c.email]
            .join(" ")
            .toLowerCase()
            .indexOf(k) !== -1;
        });
      });

      onMounted(async function () {
        try {
          var data = await PortalAPI.contacts();
          contacts.value = data.contacts || [];
        } catch (e) {
          error.value = e.message;
        } finally {
          loading.value = false;
        }
      });

      return {
        contacts: contacts,
        keyword: keyword,
        loading: loading,
        error: error,
        filtered: filtered,
        initialsOf: initialsOf
      };
    }
  };

  var Announcements = {
    template: `
      <section>
        <div class="page-head">
          <div>
            <h2>通知公告</h2>
            <p class="muted">公司动态、行政通知与安全提醒</p>
          </div>
        </div>
        <div class="announcement-list">
          <article class="card announcement" v-for="item in items" :key="item.id">
            <div class="announcement-meta">
              <span class="tag">{{ item.category }}</span>
              <span class="mono">{{ item.date }}</span>
            </div>
            <h3>{{ item.title }}</h3>
            <p>{{ item.content }}</p>
          </article>
        </div>
        <p class="empty" v-if="loading">正在加载公告...</p>
        <p class="empty" v-else-if="!items.length">{{ error || "暂无公告" }}</p>
      </section>
    `,
    setup: function () {
      var items = ref([]);
      var loading = ref(true);
      var error = ref("");

      onMounted(async function () {
        try {
          var data = await PortalAPI.announcements();
          items.value = data.announcements || [];
        } catch (e) {
          error.value = e.message;
        } finally {
          loading.value = false;
        }
      });

      return { items: items, loading: loading, error: error };
    }
  };

  var Rooms = {
    template: `
      <section>
        <div class="page-head">
          <div>
            <h2>会议室预订</h2>
            <p class="muted">查看可用会议室并提交预订申请</p>
          </div>
        </div>
        <div class="card table-card">
          <table>
            <thead>
              <tr><th>会议室</th><th>楼层</th><th>容纳人数</th><th>设备</th></tr>
            </thead>
            <tbody>
              <tr v-for="room in rooms" :key="room.id">
                <td>{{ room.name }}</td>
                <td>{{ room.floor }}</td>
                <td>{{ room.capacity }} 人</td>
                <td>{{ room.equipment }}</td>
              </tr>
            </tbody>
          </table>
          <p class="empty" v-if="!rooms.length">正在加载会议室...</p>
        </div>
        <div class="card form-card">
          <h3>提交预订</h3>
          <div class="form-grid">
            <label>会议室
              <select v-model.number="roomId">
                <option v-for="room in rooms" :key="room.id" :value="room.id">{{ room.name }}（{{ room.floor }}）</option>
              </select>
            </label>
            <label>日期
              <input type="date" v-model="date">
            </label>
            <label>开始时间
              <input type="time" v-model="start">
            </label>
            <label>结束时间
              <input type="time" v-model="end">
            </label>
            <label class="span-2">会议主题
              <input v-model.trim="subject" placeholder="例如：项目周会">
            </label>
          </div>
          <button class="btn primary" @click="book" :disabled="booking">{{ booking ? "提交中..." : "提交预订" }}</button>
          <p class="form-success" v-if="message">{{ message }}</p>
          <p class="form-error" v-if="error">{{ error }}</p>
        </div>
      </section>
    `,
    setup: function () {
      var rooms = ref([]);
      var roomId = ref(null);
      var date = ref(new Date().toISOString().slice(0, 10));
      var start = ref("09:00");
      var end = ref("10:00");
      var subject = ref("");
      var booking = ref(false);
      var message = ref("");
      var error = ref("");

      onMounted(async function () {
        try {
          var data = await PortalAPI.rooms();
          rooms.value = data.rooms || [];
          if (rooms.value.length) {
            roomId.value = rooms.value[0].id;
          }
        } catch (e) {
          error.value = e.message;
        }
      });

      async function book() {
        message.value = "";
        error.value = "";
        if (!roomId.value) {
          error.value = "请选择会议室";
          return;
        }
        if (!date.value || !start.value || !end.value) {
          error.value = "请填写完整的预订时间";
          return;
        }
        booking.value = true;
        try {
          var data = await PortalAPI.bookRoom({
            room_id: roomId.value,
            date: date.value,
            start: start.value,
            end: end.value,
            subject: subject.value
          });
          message.value = data.message + "（单号 " + data.booking_id + "）";
        } catch (e) {
          error.value = e.message;
        } finally {
          booking.value = false;
        }
      }

      return {
        rooms: rooms,
        roomId: roomId,
        date: date,
        start: start,
        end: end,
        subject: subject,
        booking: booking,
        message: message,
        error: error,
        book: book
      };
    }
  };

  var Profile = {
    template: `
      <section>
        <div class="page-head">
          <div>
            <h2>个人中心</h2>
            <p class="muted">账号信息与系统权限</p>
          </div>
        </div>
        <div class="card profile-card">
          <div class="profile-avatar">{{ initials }}</div>
          <div class="profile-info">
            <h3>{{ user.name }}</h3>
            <p class="muted">{{ user.title }} · {{ user.department }}</p>
            <dl class="kv">
              <dt>工号</dt><dd class="mono">{{ user.username }}</dd>
              <dt>邮箱</dt><dd>{{ user.email }}</dd>
              <dt>手机</dt><dd class="mono">{{ user.phone }}</dd>
              <dt>系统角色</dt>
              <dd><span class="role-badge" :class="user.role">{{ user.role === "admin" ? "管理员" : "员工" }}</span></dd>
            </dl>
          </div>
        </div>
      </section>
    `,
    setup: function () {
      var user = computed(function () {
        return PortalSession.getUser() || {};
      });
      var initials = computed(function () {
        return initialsOf(user.value && user.value.name);
      });
      return { user: user, initials: initials };
    }
  };

  var AdminShell = {
    components: { RouterLink: RouterLink, RouterView: RouterView },
    template: `
      <div class="admin-shell">
        <aside class="sidebar">
          <RouterLink to="/contacts" class="sidebar-brand">
            <span class="logo-mark">JS</span>
            <span>JS 运维</span>
          </RouterLink>
          <nav class="sidebar-nav">
            <RouterLink to="/admin/overview">系统概览</RouterLink>
            <RouterLink to="/admin/users">用户管理</RouterLink>
            <RouterLink to="/admin/settings">系统设置</RouterLink>
            <RouterLink to="/admin/logs">系统日志</RouterLink>
            <RouterLink to="/admin/ntp">NTP 同步</RouterLink>
          </nav>
          <div class="sidebar-foot">
            <RouterLink to="/contacts">← 返回办公门户</RouterLink>
          </div>
        </aside>
        <div class="admin-main">
          <header class="admin-topbar">
            <div class="admin-title">
              <strong>管理后台</strong>
              <span class="muted">/ 安全运维</span>
            </div>
            <div class="user-area">
              <span class="avatar sm">{{ initials }}</span>
              <span class="user-name">{{ user.name }}</span>
              <span class="role-badge admin">管理员</span>
              <button class="btn ghost sm" @click="logout">退出</button>
            </div>
          </header>
          <main class="admin-page">
            <RouterView />
          </main>
        </div>
      </div>
    `,
    setup: function () {
      var user = computed(function () {
        return PortalSession.getUser() || {};
      });
      var initials = computed(function () {
        return initialsOf(user.value && user.value.name);
      });
      var router = useRouter();

      function logout() {
        PortalSession.clearSession();
        router.push("/login");
      }

      return { user: user, initials: initials, logout: logout };
    }
  };

  var AdminOverview = {
    template: `
      <section>
        <div class="page-head">
          <div>
            <h2>系统概览</h2>
            <p class="muted">门户运行状态与服务器信息</p>
          </div>
          <button class="btn" @click="load">刷新</button>
        </div>
        <div class="stat-grid">
          <div class="stat-card">
            <span>用户总数</span>
            <strong>{{ data.users }}</strong>
          </div>
          <div class="stat-card">
            <span>日志文件</span>
            <strong>{{ data.logs }}</strong>
          </div>
          <div class="stat-card">
            <span>服务状态</span>
            <strong class="ok">运行中</strong>
          </div>
          <div class="stat-card">
            <span>系统版本</span>
            <strong>{{ data.version }}</strong>
          </div>
        </div>
        <div class="card">
          <h3>服务器信息</h3>
          <dl class="kv">
            <dt>主机名</dt><dd class="mono">{{ data.hostname }}</dd>
            <dt>当前时间</dt><dd class="mono">{{ data.server_time }}</dd>
            <dt>数据库</dt><dd class="mono">SQLite / /app/data/portal.db</dd>
            <dt>运行时长</dt><dd class="mono">{{ data.uptime }}</dd>
          </dl>
        </div>
      </section>
    `,
    setup: function () {
      var data = ref({
        users: 0,
        logs: 0,
        hostname: "-",
        server_time: "-",
        uptime: "-",
        version: "-"
      });

      async function load() {
        try {
          var result = await PortalAPI.adminOverview();
          data.value = Object.assign({}, data.value, result);
        } catch (e) {
          /* 页面保留上一次数据 */
        }
      }

      onMounted(load);
      return { data: data, load: load };
    }
  };

  var AdminUsers = {
    template: `
      <section>
        <div class="page-head">
          <div>
            <h2>用户管理</h2>
            <p class="muted">共 {{ users.length }} 个账号</p>
          </div>
          <button class="btn" @click="load">刷新</button>
        </div>
        <div class="card table-card">
          <table>
            <thead>
              <tr>
                <th>姓名</th>
                <th>工号</th>
                <th>部门</th>
                <th>角色</th>
                <th>登录方式</th>
                <th>手机</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="u in users" :key="u.id">
                <td>{{ u.name }}</td>
                <td class="mono">{{ u.username }}</td>
                <td>{{ u.department }}</td>
                <td><span class="role-badge" :class="u.role">{{ u.role === "admin" ? "管理员" : "员工" }}</span></td>
                <td>{{ u.sso_enabled ? "密码 / 免密" : "密码" }}</td>
                <td class="mono">{{ u.phone }}</td>
              </tr>
            </tbody>
          </table>
          <p class="empty" v-if="!users.length">正在加载用户...</p>
        </div>
      </section>
    `,
    setup: function () {
      var users = ref([]);

      async function load() {
        try {
          var data = await PortalAPI.adminUsers();
          users.value = data.users || [];
        } catch (e) {
          /* 忽略单次刷新错误 */
        }
      }

      onMounted(load);
      return { users: users, load: load };
    }
  };

  var AdminSettings = {
    template: `
      <section>
        <div class="page-head">
          <div>
            <h2>系统设置</h2>
            <p class="muted">门户基础参数与登录策略</p>
          </div>
        </div>
        <div class="card form-card">
          <div class="form-grid">
            <label>站点名称
              <input v-model.trim="form.site_name">
            </label>
            <label>会话超时（分钟）
              <input type="number" min="5" max="1440" v-model.number="form.session_timeout">
            </label>
            <label class="check-row">
              <input type="checkbox" v-model="form.maintenance"> 维护模式
            </label>
            <label class="check-row">
              <input type="checkbox" v-model="form.allow_register"> 允许自助注册
            </label>
          </div>
          <button class="btn primary" :disabled="saving" @click="save">{{ saving ? "保存中..." : "保存设置" }}</button>
          <p class="form-success" v-if="message">{{ message }}</p>
          <p class="form-error" v-if="error">{{ error }}</p>
        </div>
        <div class="card">
          <h3>说明</h3>
          <ul class="plain-list">
            <li>维护模式下，普通员工将无法访问通讯录。</li>
            <li>会话超时对管理员与员工账号同时生效。</li>
            <li>自助注册默认关闭，账号由管理员统一创建。</li>
          </ul>
        </div>
      </section>
    `,
    setup: function () {
      var form = ref({
        site_name: "",
        session_timeout: 480,
        maintenance: false,
        allow_register: false
      });
      var saving = ref(false);
      var message = ref("");
      var error = ref("");

      async function load() {
        try {
          var data = await PortalAPI.adminSettings();
          form.value = Object.assign({}, form.value, data.settings);
        } catch (e) {
          error.value = e.message;
        }
      }

      async function save() {
        message.value = "";
        error.value = "";
        saving.value = true;
        try {
          var data = await PortalAPI.adminSaveSettings(form.value);
          form.value = Object.assign({}, form.value, data.settings);
          message.value = "设置已保存";
        } catch (e) {
          error.value = e.message;
        } finally {
          saving.value = false;
        }
      }

      onMounted(load);
      return { form: form, saving: saving, message: message, error: error, save: save };
    }
  };

  var AdminLogs = {
    template: `
      <section>
        <div class="page-head">
          <div>
            <h2>系统日志</h2>
            <p class="muted">日志目录：<span class="mono">{{ dir || "/var/log/portal" }}</span></p>
          </div>
          <button class="btn" @click="load">刷新</button>
        </div>
        <div class="card table-card">
          <table>
            <thead>
              <tr>
                <th>文件名</th>
                <th>大小</th>
                <th>修改时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="f in files" :key="f.name">
                <td class="mono">{{ f.name }}</td>
                <td>{{ f.size }} B</td>
                <td class="mono">{{ f.mtime }}</td>
                <td><button class="btn sm" @click="download(f.name)">下载</button></td>
              </tr>
            </tbody>
          </table>
          <p class="empty" v-if="!files.length">暂无日志文件</p>
          <p class="form-error" v-if="error">{{ error }}</p>
        </div>
        <p class="hint-line">日志默认保留最近 7 天，请按需下载归档。</p>
      </section>
    `,
    setup: function () {
      var files = ref([]);
      var dir = ref("");
      var error = ref("");

      async function load() {
        error.value = "";
        try {
          var data = await PortalAPI.adminLogs();
          files.value = data.files || [];
          dir.value = data.dir || "";
        } catch (e) {
          error.value = e.message;
        }
      }

      async function download(name) {
        error.value = "";
        try {
          await PortalAPI.downloadLog(name);
        } catch (e) {
          error.value = e.message;
        }
      }

      onMounted(load);
      return { files: files, dir: dir, error: error, load: load, download: download };
    }
  };

  var AdminNtp = {
    template: `
      <section>
        <div class="page-head">
          <div>
            <h2>NTP 时间同步</h2>
            <p class="muted">配置上游时间服务器，保持系统时钟准确</p>
          </div>
        </div>
        <div class="card form-card">
          <label for="ntp-server">NTP 服务器地址</label>
          <div class="inline-form">
            <input id="ntp-server" v-model.trim="server" placeholder="例如 ntp.example.com" :disabled="loading" @keyup.enter="sync">
            <button class="btn primary" :disabled="loading" @click="sync">
              {{ loading ? "提交中..." : "立即同步" }}
            </button>
          </div>
          <p class="muted small">支持域名或 IP 地址；同步任务在后台执行。</p>
          <p class="form-success" v-if="message">{{ message }}</p>
          <p class="form-error" v-if="error">{{ error }}</p>
        </div>
        <div class="card">
          <h3>同步说明</h3>
          <ul class="plain-list">
            <li>系统默认每 6 小时自动同步一次系统时间。</li>
            <li>手动同步会立即触发一次时间校准任务。</li>
            <li>若上游服务器不可达，任务将在超时后自动结束。</li>
          </ul>
        </div>
      </section>
    `,
    setup: function () {
      var server = ref("");
      var loading = ref(false);
      var message = ref("");
      var error = ref("");

      async function sync() {
        message.value = "";
        error.value = "";
        if (!server.value) {
          error.value = "请输入 NTP 服务器地址";
          return;
        }
        loading.value = true;
        try {
          var data = await PortalAPI.ntpSync(server.value);
          message.value = data.message || "同步任务已提交";
        } catch (e) {
          error.value = e.message;
        } finally {
          loading.value = false;
        }
      }

      return { server: server, loading: loading, message: message, error: error, sync: sync };
    }
  };

  var routes = [
    { path: "/login", component: Login, meta: { guest: true } },
    {
      path: "/",
      component: AppShell,
      meta: { auth: true },
      children: [
        { path: "", redirect: "/contacts" },
        { path: "announcements", component: Announcements },
        { path: "contacts", component: Contacts },
        { path: "rooms", component: Rooms },
        { path: "profile", component: Profile }
      ]
    },
    {
      path: "/admin",
      component: AdminShell,
      meta: { auth: true, admin: true },
      children: [
        { path: "", redirect: "/admin/overview" },
        { path: "overview", component: AdminOverview },
        { path: "users", component: AdminUsers },
        { path: "settings", component: AdminSettings },
        { path: "logs", component: AdminLogs },
        { path: "ntp", component: AdminNtp }
      ]
    },
    { path: "/:pathMatch(.*)*", redirect: "/contacts" }
  ];

  var router = createRouter({
    history: createWebHashHistory(),
    routes: routes
  });

  router.beforeEach(async function (to) {
    var token = PortalSession.getToken();
    var user = PortalSession.getUser();

    if (token && !user) {
      try {
        var data = await PortalAPI.me();
        user = data.user;
        PortalSession.setSession(token, user);
      } catch (e) {
        PortalSession.clearSession();
        token = "";
        user = null;
      }
    }

    if (to.meta.auth && !token) return "/login";
    if (to.meta.admin && (!user || user.role !== "admin")) return "/contacts";
    if (to.meta.guest && token) return "/contacts";
    return true;
  });

  var app = Vue.createApp({
    components: { RouterView: RouterView },
    template: "<RouterView />"
  });

  app.use(router);
  app.mount("#app");
})();
