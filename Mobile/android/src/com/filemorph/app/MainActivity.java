package com.filemorph.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.media.MediaScannerConnection;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.provider.MediaStore;
import android.util.Base64;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.webkit.DownloadListener;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

public class MainActivity extends Activity {

    private static final String APP_HOST = "filemorph.local";
    private static final String START_URL = "https://" + APP_HOST + "/index.html";
    private static final int REQ_FILE_CHOOSER = 1001;
    private static final int REQ_WRITE_PERM = 1002;

    private WebView webView;
    private ValueCallback<Uri[]> filePathCallback;

    private final Map<String, File> pendingSaves = new ConcurrentHashMap<>();
    private final Map<String, String> pendingSaveNames = new ConcurrentHashMap<>();
    private final Map<String, String> pendingSaveMimes = new ConcurrentHashMap<>();
    private final Map<String, File> pendingUploads = new ConcurrentHashMap<>();
    private final Map<String, AtomicBoolean> cancelFlags = new ConcurrentHashMap<>();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        // Request legacy storage permission on Android 6-9 for public Downloads writes
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M && Build.VERSION.SDK_INT <= Build.VERSION_CODES.P) {
            if (checkSelfPermission(android.Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{android.Manifest.permission.WRITE_EXTERNAL_STORAGE}, REQ_WRITE_PERM);
            }
        }

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#000000"));
        setContentView(root);

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#000000"));
        webView.setOverScrollMode(View.OVER_SCROLL_NEVER);
        webView.setVerticalScrollBarEnabled(false);
        webView.setHorizontalScrollBarEnabled(false);
        root.addView(webView, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
        ));

        configureWebView();
        applySystemBarColors(true, "#000000");
        webView.loadUrl(START_URL);
    }

    private void configureWebView() {
        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setTextZoom(100);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);

        webView.addJavascriptInterface(new Bridge(), "FileMorphBridge");

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (uri != null && APP_HOST.equals(uri.getHost())) {
                    String path = uri.getPath();
                    if (path == null || path.equals("/")) path = "/index.html";
                    String assetPath = "www" + path;
                    try {
                        InputStream is = getAssets().open(assetPath);
                        String mime = guessMime(assetPath);
                        Map<String, String> headers = new HashMap<>();
                        headers.put("Cache-Control", "no-cache");
                        headers.put("Access-Control-Allow-Origin", "*");
                        return new WebResourceResponse(mime, "UTF-8", 200, "OK", headers, is);
                    } catch (Exception e) {
                        return new WebResourceResponse("text/plain", "UTF-8", 404, "Not Found", null,
                                new ByteArrayInputStream("Not Found".getBytes()));
                    }
                }
                return super.shouldInterceptRequest(view, request);
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (uri != null && APP_HOST.equals(uri.getHost())) {
                    return false;
                }
                return true;
            }
        });

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView wv, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (filePathCallback != null) {
                    filePathCallback.onReceiveValue(null);
                    filePathCallback = null;
                }
                filePathCallback = callback;

                try {
                    Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                    intent.addCategory(Intent.CATEGORY_OPENABLE);

                    String[] types = params.getAcceptTypes();
                    if (types != null && types.length > 0 && types[0] != null && !types[0].isEmpty()) {
                        if (types.length == 1) {
                            String t = types[0].trim();
                            if (t.contains(",")) {
                                String[] split = t.split(",");
                                intent.setType("*/*");
                                intent.putExtra(Intent.EXTRA_MIME_TYPES, cleanMimeArray(split));
                            } else {
                                intent.setType(mapAcceptToMime(t));
                            }
                        } else {
                            intent.setType("*/*");
                            intent.putExtra(Intent.EXTRA_MIME_TYPES, cleanMimeArray(types));
                        }
                    } else {
                        intent.setType("*/*");
                    }

                    boolean allowMulti = params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE;
                    intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, allowMulti);

                    startActivityForResult(Intent.createChooser(intent, "Select file"), REQ_FILE_CHOOSER);
                    return true;
                } catch (ActivityNotFoundException e) {
                    filePathCallback = null;
                    Toast.makeText(MainActivity.this, "No file picker found", Toast.LENGTH_SHORT).show();
                    return false;
                }
            }
        });

        webView.setDownloadListener(new DownloadListener() {
            @Override
            public void onDownloadStart(String url, String userAgent, String contentDisposition, String mimetype, long contentLength) {
                // Blob/data downloads are routed cleanly through FileMorphBridge.
            }
        });
    }

    private String[] cleanMimeArray(String[] raw) {
        java.util.ArrayList<String> list = new java.util.ArrayList<>();
        for (String r : raw) {
            if (r == null) continue;
            String m = mapAcceptToMime(r.trim());
            if (!m.isEmpty() && !list.contains(m)) list.add(m);
        }
        return list.isEmpty() ? new String[]{"*/*"} : list.toArray(new String[0]);
    }

    private String mapAcceptToMime(String token) {
        if (token.isEmpty()) return "*/*";
        if (token.equalsIgnoreCase(".pdf")) return "application/pdf";
        if (token.startsWith(".")) return "*/*";
        return token;
    }

    private String guessMime(String path) {
        String p = path.toLowerCase(Locale.US);
        if (p.endsWith(".html")) return "text/html";
        if (p.endsWith(".css")) return "text/css";
        if (p.endsWith(".js") || p.endsWith(".mjs")) return "application/javascript";
        if (p.endsWith(".json")) return "application/json";
        if (p.endsWith(".png")) return "image/png";
        if (p.endsWith(".jpg") || p.endsWith(".jpeg")) return "image/jpeg";
        if (p.endsWith(".webp")) return "image/webp";
        if (p.endsWith(".svg")) return "image/svg+xml";
        if (p.endsWith(".woff2")) return "font/woff2";
        return "application/octet-stream";
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_FILE_CHOOSER && filePathCallback != null) {
            Uri[] results = null;
            if (resultCode == RESULT_OK && data != null) {
                if (data.getClipData() != null) {
                    int n = data.getClipData().getItemCount();
                    results = new Uri[n];
                    for (int i = 0; i < n; i++) {
                        results[i] = data.getClipData().getItemAt(i).getUri();
                    }
                } else if (data.getData() != null) {
                    results = new Uri[]{data.getData()};
                }
            }
            filePathCallback.onReceiveValue(results);
            filePathCallback = null;
        }
    }

    private void applySystemBarColors(boolean isDark, String hexColor) {
        try {
            int color = Color.parseColor(hexColor);
            Window w = getWindow();
            w.setStatusBarColor(color);
            w.setNavigationBarColor(color);
            View decor = w.getDecorView();
            int flags = decor.getSystemUiVisibility();
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                if (!isDark) flags |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
                else flags &= ~View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                if (!isDark) flags |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
                else flags &= ~View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            }
            decor.setSystemUiVisibility(flags);
        } catch (Exception ignored) {
        }
    }

    private String sanitizeFilename(String name) {
        if (name == null || name.trim().isEmpty()) return "filemorph_output.bin";
        return name.replaceAll("[\\\\/:*?\"<>|]", "_").trim();
    }

    Uri saveFileToDownloads(File sourceFile, String displayName, String mimeType) throws Exception {
        String safeName = sanitizeFilename(displayName);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ContentValues cv = new ContentValues();
            cv.put(MediaStore.Downloads.DISPLAY_NAME, safeName);
            cv.put(MediaStore.Downloads.MIME_TYPE, mimeType != null && !mimeType.isEmpty() ? mimeType : "application/octet-stream");
            cv.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/FileMorph");
            cv.put(MediaStore.Downloads.IS_PENDING, 1);

            ContentResolver cr = getContentResolver();
            Uri itemUri = cr.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv);
            if (itemUri == null) throw new Exception("Unable to create Downloads entry");
            try (InputStream in = new FileInputStream(sourceFile); OutputStream out = cr.openOutputStream(itemUri)) {
                if (out == null) throw new Exception("Unable to open output stream");
                byte[] buf = new byte[65536];
                int len;
                while ((len = in.read(buf)) > 0) out.write(buf, 0, len);
                out.flush();
            }
            cv.clear();
            cv.put(MediaStore.Downloads.IS_PENDING, 0);
            cr.update(itemUri, cv, null, null);
            return itemUri;
        } else {
            File dir = new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "FileMorph");
            if (!dir.exists() && !dir.mkdirs()) {
                dir = getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
            }
            File dst = uniqueFile(dir, safeName);
            try (InputStream in = new FileInputStream(sourceFile); OutputStream out = new FileOutputStream(dst)) {
                byte[] buf = new byte[65536];
                int len;
                while ((len = in.read(buf)) > 0) out.write(buf, 0, len);
                out.flush();
            }
            MediaScannerConnection.scanFile(this, new String[]{dst.getAbsolutePath()}, new String[]{mimeType}, null);
            return Uri.fromFile(dst);
        }
    }

    private File uniqueFile(File dir, String name) {
        File f = new File(dir, name);
        if (!f.exists()) return f;
        int dot = name.lastIndexOf('.');
        String stem = dot > 0 ? name.substring(0, dot) : name;
        String ext = dot > 0 ? name.substring(dot) : "";
        for (int i = 1; i < 999; i++) {
            File cand = new File(dir, stem + "_" + i + ext);
            if (!cand.exists()) return cand;
        }
        return new File(dir, stem + "_" + System.currentTimeMillis() + ext);
    }

    private void emitJsProgress(String jobId, int pct, String label) {
        String safeLabel = label == null ? "" : label.replace("\\", "\\\\").replace("'", "\\'");
        String js = "if(window.__onNativeProgress)window.__onNativeProgress('" + jobId + "'," + pct + ",'" + safeLabel + "');";
        runOnUiThread(() -> {
            if (webView != null) webView.evaluateJavascript(js, null);
        });
    }

    private void emitJsDone(String jobId, JSONObject result) {
        String encoded = JSONObject.quote(result.toString());
        String js = "if(window.__onNativeDone)window.__onNativeDone('" + jobId + "'," + encoded + ");";
        runOnUiThread(() -> {
            if (webView != null) webView.evaluateJavascript(js, null);
        });
    }

    private class Bridge {

        @JavascriptInterface
        public String startSave(String filename, String mimeType) {
            try {
                String id = UUID.randomUUID().toString();
                File tmp = new File(getCacheDir(), "save_" + id + ".tmp");
                pendingSaves.put(id, tmp);
                pendingSaveNames.put(id, filename);
                pendingSaveMimes.put(id, mimeType);
                return id;
            } catch (Exception e) {
                return "";
            }
        }

        @JavascriptInterface
        public boolean writeChunk(String saveId, String base64Chunk) {
            File tmp = pendingSaves.get(saveId);
            if (tmp == null) return false;
            try (FileOutputStream fos = new FileOutputStream(tmp, true)) {
                byte[] bytes = Base64.decode(base64Chunk, Base64.DEFAULT);
                fos.write(bytes);
                return true;
            } catch (Exception e) {
                return false;
            }
        }

        @JavascriptInterface
        public String finishSave(String saveId) {
            JSONObject out = new JSONObject();
            File tmp = pendingSaves.remove(saveId);
            String name = pendingSaveNames.remove(saveId);
            String mime = pendingSaveMimes.remove(saveId);
            try {
                if (tmp == null || !tmp.exists()) throw new Exception("Temp save missing");
                Uri uri = saveFileToDownloads(tmp, name, mime);
                out.put("ok", true);
                out.put("name", sanitizeFilename(name));
                out.put("uri", uri.toString());
                out.put("size", tmp.length());
            } catch (Exception e) {
                try {
                    out.put("ok", false);
                    out.put("error", e.getMessage());
                } catch (Exception ignored) {
                }
            } finally {
                if (tmp != null && tmp.exists()) tmp.delete();
            }
            return out.toString();
        }

        @JavascriptInterface
        public String startTempUpload(String filename) {
            try {
                String id = UUID.randomUUID().toString();
                File stageDir = new File(getCacheDir(), "staging");
                if (!stageDir.exists()) stageDir.mkdirs();
                String ext = "";
                int dot = filename.lastIndexOf('.');
                if (dot >= 0) ext = filename.substring(dot);
                File tmp = new File(stageDir, "in_" + id + ext);
                pendingUploads.put(id, tmp);
                return id;
            } catch (Exception e) {
                return "";
            }
        }

        @JavascriptInterface
        public boolean writeTempChunk(String uploadId, String base64Chunk) {
            File tmp = pendingUploads.get(uploadId);
            if (tmp == null) return false;
            try (FileOutputStream fos = new FileOutputStream(tmp, true)) {
                fos.write(Base64.decode(base64Chunk, Base64.DEFAULT));
                return true;
            } catch (Exception e) {
                return false;
            }
        }

        @JavascriptInterface
        public String finishTempUpload(String uploadId) {
            JSONObject out = new JSONObject();
            File tmp = pendingUploads.remove(uploadId);
            try {
                if (tmp == null || !tmp.exists()) throw new Exception("Upload failed");
                out.put("ok", true);
                out.put("path", tmp.getAbsolutePath());
            } catch (Exception e) {
                try {
                    out.put("ok", false);
                    out.put("error", e.getMessage());
                } catch (Exception ignored) {
                }
            }
            return out.toString();
        }

        @JavascriptInterface
        public void processVideoAsync(String jobId, String toolId, String inputPath, String outName, String optsJson) {
            AtomicBoolean cancelled = new AtomicBoolean(false);
            cancelFlags.put(jobId, cancelled);
            new Thread(() -> {
                File inFile = new File(inputPath);
                File outFile = new File(getCacheDir(), "vid_" + jobId + ".mp4");
                JSONObject res = new JSONObject();
                try {
                    JSONObject opts = new JSONObject(optsJson == null ? "{}" : optsJson);
                    VideoProcessor.process(
                            toolId, inFile, outFile, opts, cancelled,
                            (pct, lbl) -> emitJsProgress(jobId, pct, lbl)
                    );
                    if (cancelled.get()) {
                        res.put("ok", false);
                        res.put("cancelled", true);
                    } else {
                        Uri saved = saveFileToDownloads(outFile, outName, "video/mp4");
                        res.put("ok", true);
                        res.put("name", sanitizeFilename(outName));
                        res.put("uri", saved.toString());
                        res.put("size", outFile.length());
                    }
                } catch (Exception e) {
                    try {
                        res.put("ok", false);
                        res.put("cancelled", cancelled.get());
                        res.put("error", e.getMessage() != null ? e.getMessage() : "Video processing failed");
                    } catch (Exception ignored) {
                    }
                } finally {
                    cancelFlags.remove(jobId);
                    if (inFile.exists()) inFile.delete();
                    if (outFile.exists()) outFile.delete();
                }
                emitJsDone(jobId, res);
            }).start();
        }

        @JavascriptInterface
        public void cancelJob(String jobId) {
            AtomicBoolean flag = cancelFlags.get(jobId);
            if (flag != null) flag.set(true);
        }

        @JavascriptInterface
        public void shareUri(String uriStr, String mimeType) {
            runOnUiThread(() -> {
                try {
                    Uri uri = Uri.parse(uriStr);
                    Intent send = new Intent(Intent.ACTION_SEND);
                    send.setType(mimeType != null && !mimeType.isEmpty() ? mimeType : "*/*");
                    send.putExtra(Intent.EXTRA_STREAM, uri);
                    send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    startActivity(Intent.createChooser(send, "Share file"));
                } catch (Exception e) {
                    Toast.makeText(MainActivity.this, "Cannot share file", Toast.LENGTH_SHORT).show();
                }
            });
        }

        @JavascriptInterface
        public void setSystemBars(boolean isDark, String hexColor) {
            runOnUiThread(() -> applySystemBarColors(isDark, hexColor));
        }

        @JavascriptInterface
        public void vibrate(String kind) {
            try {
                Vibrator v = (Vibrator) getSystemService(VIBRATOR_SERVICE);
                if (v == null || !v.hasVibrator()) return;
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    long ms = "success".equals(kind) ? 28 : "error".equals(kind) ? 45 : 12;
                    v.vibrate(VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE));
                } else {
                    v.vibrate("light".equals(kind) ? 12 : 30);
                }
            } catch (Exception ignored) {
            }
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
        for (AtomicBoolean flag : cancelFlags.values()) flag.set(true);
        cancelFlags.clear();
        if (webView != null) {
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }
}
