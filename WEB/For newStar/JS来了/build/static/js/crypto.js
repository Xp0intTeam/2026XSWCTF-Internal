(function (global) {
  "use strict";

  var AES_KEY = CryptoJS.enc.Utf8.parse("P0rtal@2025Key!!");
  var AES_IV = CryptoJS.enc.Utf8.parse("2025@PortalIV16!");

  function encrypt(value) {
    return CryptoJS.AES.encrypt(String(value), AES_KEY, {
      iv: AES_IV,
      mode: CryptoJS.mode.CBC,
      padding: CryptoJS.pad.Pkcs7
    }).toString();
  }

  function decrypt(value) {
    var bytes = CryptoJS.AES.decrypt(String(value), AES_KEY, {
      iv: AES_IV,
      mode: CryptoJS.mode.CBC,
      padding: CryptoJS.pad.Pkcs7
    });
    return bytes.toString(CryptoJS.enc.Utf8);
  }

  global.PortalCrypto = {
    encrypt: encrypt,
    decrypt: decrypt
  };
})(window);
