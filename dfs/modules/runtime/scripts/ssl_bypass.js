Java.perform(function () {
  function sendSafe(message) {
    try { send(message); } catch (_e) {}
  }

  try {
    var X509TrustManager = Java.use('javax.net.ssl.X509TrustManager');
    var SSLContext = Java.use('javax.net.ssl.SSLContext');
    var TrustManager = Java.registerClass({
      name: 'com.dfs.TrustManagerImpl',
      implements: [X509TrustManager],
      methods: {
        checkClientTrusted: function (_chain, _authType) {},
        checkServerTrusted: function (_chain, _authType) {},
        getAcceptedIssuers: function () { return []; }
      }
    });
    var TrustManagers = [TrustManager.$new()];
    SSLContext.init.overload('[Ljavax.net.ssl.KeyManager;', '[Ljavax.net.ssl.TrustManager;', 'java.security.SecureRandom')
      .implementation = function (km, _tm, sr) {
        sendSafe('[ssl_bypass] SSLContext.init overridden');
        return this.init(km, TrustManagers, sr);
      };
  } catch (e) {
    sendSafe('[ssl_bypass] TrustManager hook error: ' + e);
  }

  try {
    var TrustManagerImpl = Java.use('com.android.org.conscrypt.TrustManagerImpl');
    TrustManagerImpl.checkTrustedRecursive.implementation = function () {
      sendSafe('[ssl_bypass] TrustManagerImpl.checkTrustedRecursive bypassed');
      return Java.use('java.util.ArrayList').$new();
    };
    TrustManagerImpl.verifyChain.implementation = function (chain) {
      sendSafe('[ssl_bypass] TrustManagerImpl.verifyChain bypassed');
      return chain;
    };
  } catch (e) {
    sendSafe('[ssl_bypass] TrustManagerImpl not available: ' + e);
  }

  try {
    var CertificatePinner = Java.use('okhttp3.CertificatePinner');
    var overloads = CertificatePinner.check.overloads;
    for (var i = 0; i < overloads.length; i++) {
      overloads[i].implementation = function () {
        sendSafe('[ssl_bypass] OkHttp CertificatePinner.check bypassed');
        return;
      };
    }
  } catch (e) {
    sendSafe('[ssl_bypass] OkHttp not available: ' + e);
  }

  try {
    var WebViewClient = Java.use('android.webkit.WebViewClient');
    WebViewClient.onReceivedSslError.overload('android.webkit.WebView', 'android.webkit.SslErrorHandler', 'android.net.http.SslError')
      .implementation = function (_view, handler, error) {
        sendSafe('[ssl_bypass] WebViewClient SSL error bypassed: ' + error);
        handler.proceed();
      };
  } catch (e) {
    sendSafe('[ssl_bypass] WebViewClient not available: ' + e);
  }

  try {
    var FlutterPinning = Java.use('diefferson.http_certificate_pinning.HttpCertificatePinning');
    FlutterPinning.checkConnexion.implementation = function () {
      sendSafe('[ssl_bypass] Flutter pinning bypassed');
      return true;
    };
  } catch (e) {
    sendSafe('[ssl_bypass] Flutter plugin not available: ' + e);
  }

  try {
    var TrustKit = Java.use('com.datatheorem.android.trustkit.pinning.OkHostnameVerifier');
    TrustKit.verify.overload('java.lang.String', 'javax.net.ssl.SSLSession').implementation = function () {
      sendSafe('[ssl_bypass] TrustKit verify bypassed');
      return true;
    };
  } catch (e) {
    sendSafe('[ssl_bypass] TrustKit not available: ' + e);
  }

  try {
    var AllowAllHostnameVerifier = Java.use('org.apache.http.conn.ssl.AllowAllHostnameVerifier');
    var SSLSocketFactory = Java.use('org.apache.http.conn.ssl.SSLSocketFactory');
    SSLSocketFactory.setHostnameVerifier.implementation = function (_verifier) {
      sendSafe('[ssl_bypass] Apache SSLSocketFactory setHostnameVerifier overridden');
      return this.setHostnameVerifier(AllowAllHostnameVerifier.$new());
    };
  } catch (e) {
    sendSafe('[ssl_bypass] Apache HttpClient not available: ' + e);
  }
});

// Native BoringSSL / Flutter / Cronet certificate verification bypass
setTimeout(function () {
  try {
    var targetLibs = ['libflutter.so', 'libcronet.so', 'libboringssl.so'];
    targetLibs.forEach(function (libName) {
      var mod = Process.findModuleByName(libName);
      if (mod) {
        var symbols = mod.enumerateSymbols();
        for (var i = 0; i < symbols.length; i++) {
          var sym = symbols[i];
          if (sym.name.indexOf('session_verify_cert_chain') !== -1 ||
              sym.name.indexOf('ssl_crypto_x509_session_verify_cert_chain') !== -1) {
            Interceptor.attach(sym.address, {
              onLeave: function (retval) {
                try { send('[ssl_bypass] ' + libName + ' ' + sym.name + ' returned 1 (success)'); } catch (_e) {}
                retval.replace(ptr(1));
              }
            });
          }
        }
      }
    });
  } catch (_err) {}
}, 500);