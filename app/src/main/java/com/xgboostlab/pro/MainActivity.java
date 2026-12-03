package com.xgboostlab.pro;

import android.app.Activity;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.OpenableColumns;
import android.util.Log;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {

    private static final String TAG = "XGBoostLabPro";
    private static final int REQUEST_PICK = 1001;
    private static final int REQUEST_SAVE = 1002;

    private WebView webView;
    private PyObject api;
    private final ExecutorService executor = Executors.newFixedThreadPool(2);
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private volatile boolean configured = false;

    private String pendingPickId;
    private String pendingSaveId;
    private String pendingSavePath;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (!Python.isStarted()) {
            Python.start(new AndroidPlatform(this));
        }
        webView = new WebView(this);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccessFromFileURLs(true);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        settings.setTextZoom(100);
        webView.setBackgroundColor(0xFFF6F5F2);
        webView.setWebViewClient(new WebViewClient());
        webView.addJavascriptInterface(new Bridge(), "Android");
        setContentView(webView);
        webView.loadUrl("file:///android_asset/ui/index.html");
    }

    private synchronized PyObject api() {
        if (api == null) {
            api = Python.getInstance().getModule("xgb_lab.api");
        }
        return api;
    }

    private void ensureConfigured() throws Exception {
        if (configured) {
            return;
        }
        synchronized (this) {
            if (configured) {
                return;
            }
            JSONObject args = new JSONObject();
            args.put("files_dir", getFilesDir().getAbsolutePath());
            args.put("cache_dir", getCacheDir().getAbsolutePath());
            args.put("native_lib_dir", getApplicationInfo().nativeLibraryDir);
            api().callAttr("configure", args.toString()).toString();
            configured = true;
        }
    }

    private String errorJson(Throwable throwable) {
        try {
            JSONObject error = new JSONObject();
            error.put("ok", false);
            error.put("error", throwable.toString());
            error.put("trace", Log.getStackTraceString(throwable));
            return error.toString();
        } catch (Exception ignored) {
            return "{\"ok\":false,\"error\":\"Bilinmeyen hata\"}";
        }
    }

    private void deliverResult(String id, String response) {
        String script = "window.__pyResult(" + JSONObject.quote(id) + "," + JSONObject.quote(response) + ");";
        mainHandler.post(() -> {
            if (webView != null) {
                webView.evaluateJavascript(script, null);
            }
        });
    }

    private void deliverPicked(String id, String path, String name) {
        String script = "window.__filePicked(" + JSONObject.quote(id) + "," + JSONObject.quote(path) + "," + JSONObject.quote(name) + ");";
        mainHandler.post(() -> {
            if (webView != null) {
                webView.evaluateJavascript(script, null);
            }
        });
    }

    private void deliverSaved(String id, boolean ok, String message) {
        String script = "window.__fileSaved(" + JSONObject.quote(id) + "," + (ok ? "true" : "false") + "," + JSONObject.quote(message) + ");";
        mainHandler.post(() -> {
            if (webView != null) {
                webView.evaluateJavascript(script, null);
            }
        });
    }

    private String queryName(Uri uri) {
        String name = null;
        try (Cursor cursor = getContentResolver().query(uri, null, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) {
                int index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (index >= 0) {
                    name = cursor.getString(index);
                }
            }
        } catch (Exception ignored) {
        }
        if (name == null || name.trim().isEmpty()) {
            name = uri.getLastPathSegment();
        }
        return name == null ? "veri.csv" : name;
    }

    private String safeName(String name) {
        String cleaned = name.replaceAll("[^A-Za-z0-9._-]", "_");
        if (cleaned.isEmpty()) {
            cleaned = "dosya";
        }
        return cleaned;
    }

    private void copyUriToFile(Uri uri, File destination) throws Exception {
        try (InputStream input = new BufferedInputStream(getContentResolver().openInputStream(uri));
             OutputStream output = new BufferedOutputStream(new FileOutputStream(destination))) {
            if (input == null) {
                throw new IllegalStateException("Dosya acilamadi");
            }
            byte[] buffer = new byte[65536];
            int read;
            while ((read = input.read(buffer)) > 0) {
                output.write(buffer, 0, read);
            }
        }
    }

    private void copyFileToUri(File source, Uri destination) throws Exception {
        try (InputStream input = new BufferedInputStream(new java.io.FileInputStream(source));
             OutputStream output = new BufferedOutputStream(getContentResolver().openOutputStream(destination))) {
            if (output == null) {
                throw new IllegalStateException("Hedef dosya acilamadi");
            }
            byte[] buffer = new byte[65536];
            int read;
            while ((read = input.read(buffer)) > 0) {
                output.write(buffer, 0, read);
            }
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_PICK) {
            final String id = pendingPickId;
            pendingPickId = null;
            if (resultCode != RESULT_OK || data == null || data.getData() == null) {
                deliverPicked(id, "", "");
                return;
            }
            final Uri uri = data.getData();
            final String displayName = queryName(uri);
            executor.execute(() -> {
                try {
                    File destination = new File(getCacheDir(), "import_" + System.currentTimeMillis() + "_" + safeName(displayName));
                    copyUriToFile(uri, destination);
                    deliverPicked(id, destination.getAbsolutePath(), displayName);
                } catch (Throwable throwable) {
                    Log.e(TAG, "Dosya kopyalanamadi", throwable);
                    deliverPicked(id, "", "");
                }
            });
            return;
        }
        if (requestCode == REQUEST_SAVE) {
            final String id = pendingSaveId;
            final String source = pendingSavePath;
            pendingSaveId = null;
            pendingSavePath = null;
            if (resultCode != RESULT_OK || data == null || data.getData() == null || source == null) {
                deliverSaved(id, false, "Kaydetme iptal edildi");
                return;
            }
            final Uri uri = data.getData();
            executor.execute(() -> {
                try {
                    copyFileToUri(new File(source), uri);
                    deliverSaved(id, true, "Model kaydedildi");
                } catch (Throwable throwable) {
                    Log.e(TAG, "Model kaydedilemedi", throwable);
                    deliverSaved(id, false, throwable.toString());
                }
            });
        }
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        executor.shutdownNow();
        if (webView != null) {
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }

    public class Bridge {

        @JavascriptInterface
        public void invoke(String id, String method, String argsJson) {
            executor.execute(() -> {
                String response;
                try {
                    ensureConfigured();
                    response = api().callAttr("invoke", method, argsJson == null ? "" : argsJson).toString();
                } catch (Throwable throwable) {
                    Log.e(TAG, "Python cagrisi basarisiz: " + method, throwable);
                    response = errorJson(throwable);
                }
                deliverResult(id, response);
            });
        }

        @JavascriptInterface
        public void pickFile(String id, String kind) {
            mainHandler.post(() -> {
                pendingPickId = id;
                Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("*/*");
                if ("csv".equals(kind)) {
                    intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{
                            "text/*",
                            "application/csv",
                            "text/comma-separated-values",
                            "application/vnd.ms-excel"
                    });
                }
                try {
                    startActivityForResult(intent, REQUEST_PICK);
                } catch (Exception exception) {
                    pendingPickId = null;
                    deliverPicked(id, "", "");
                    Toast.makeText(MainActivity.this, "Dosya secici acilamadi", Toast.LENGTH_SHORT).show();
                }
            });
        }

        @JavascriptInterface
        public void saveFile(String id, String sourcePath, String suggestedName) {
            mainHandler.post(() -> {
                pendingSaveId = id;
                pendingSavePath = sourcePath;
                Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("application/json");
                intent.putExtra(Intent.EXTRA_TITLE, suggestedName);
                try {
                    startActivityForResult(intent, REQUEST_SAVE);
                } catch (Exception exception) {
                    pendingSaveId = null;
                    pendingSavePath = null;
                    deliverSaved(id, false, "Kaydetme ekrani acilamadi");
                }
            });
        }
    }
}
