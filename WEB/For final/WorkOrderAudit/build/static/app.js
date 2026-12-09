/* 零依赖、无内联脚本：CSP 只允许 'self' 的脚本体。 */
(function () {
  "use strict";

  function byteLength(text) {
    if (window.TextEncoder) {
      return new TextEncoder().encode(text).length;
    }
    var bytes = 0;
    for (var i = 0; i < text.length; i += 1) {
      var code = text.charCodeAt(i);
      if (code < 0x80) {
        bytes += 1;
      } else if (code < 0x800) {
        bytes += 2;
      } else if (code >= 0xd800 && code <= 0xdbff) {
        bytes += 4;
        i += 1;
      } else {
        bytes += 3;
      }
    }
    return bytes;
  }

  function refreshCounter(input, target, limit) {
    var used = byteLength(input.value);
    var chars = input.value.length;
    target.textContent = used + " / " + limit + " 字节 · " + chars + " 字符";
    target.classList.toggle("over-limit", used > limit);
  }

  function wireCounters() {
    var fields = document.querySelectorAll("textarea, input[type=text]");
    Array.prototype.forEach.call(fields, function (input) {
      var target = document.querySelector('[data-counter-for="' + input.name + '"]');
      if (!target) {
        return;
      }
      var limit = Number(input.getAttribute("maxlength")) || 4096;
      var update = function () {
        refreshCounter(input, target, limit);
      };
      input.addEventListener("input", update);
      update();
    });
  }

  function revealHashTarget() {
    var id = window.location.hash.slice(1);
    if (!id) {
      return;
    }
    var node = document.getElementById(id);
    if (node && node.tagName === "DETAILS") {
      node.open = true;
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    wireCounters();
    revealHashTarget();
  });

  window.addEventListener("hashchange", revealHashTarget);
})();
