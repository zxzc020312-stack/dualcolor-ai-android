package com.dualresearch.dualcaiv81;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.util.Log;
import android.view.ViewGroup;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.SslErrorHandler;
import android.net.http.SslError;
import android.widget.Toast;

import androidx.annotation.Nullable;
import androidx.core.content.FileProvider;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public class MainActivity extends Activity {
    private static final String TAG = "DualColorAI";
    private static final int REQUEST_FILE_CHOOSER = 4101;
    private static final int REQUEST_CREATE_DOCUMENT = 4102;
    private static final String START_URL = "file:///android_asset/index.html";

    private WebView webView;
    private ValueCallback<Uri[]> filePathCallback;
    private Uri cameraPhotoUri;
    private String pendingExportName;
    private String pendingExportMime;
    private String pendingExportContent;

    @Override
    protected void onCreate(@Nullable Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(Color.rgb(16, 43, 73));
        getWindow().setNavigationBarColor(Color.rgb(16, 43, 73));
        createWebView();
    }

    private void createWebView() {
        webView = new WebView(this);
        webView.setLayoutParams(new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT));
        webView.setBackgroundColor(Color.WHITE);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        // The app loads only its bundled, trusted HTML. This is needed for its
        // official lottery-data fetch requests from the packaged file origin.
        settings.setAllowFileAccessFromFileURLs(true);
        settings.setAllowUniversalAccessFromFileURLs(true);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setLoadsImagesAutomatically(true);
        settings.setDefaultTextEncodingName("UTF-8");
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);

        webView.addJavascriptInterface(new AndroidBridge(), "AndroidBridge");
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return handleNavigation(request.getUrl());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return handleNavigation(Uri.parse(url));
            }

            @Override
            public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
                // Never bypass certificate validation for external requests.
                handler.cancel();
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view,
                                             ValueCallback<Uri[]> filePathCallback,
                                             FileChooserParams fileChooserParams) {
                return showFileChooser(filePathCallback, fileChooserParams);
            }

            @Override
            public boolean onConsoleMessage(ConsoleMessage message) {
                Log.d(TAG, message.message() + " (" + message.sourceId() + ":" + message.lineNumber() + ")");
                return true;
            }
        });
        if (Build.VERSION.SDK_INT >= 35) {
            android.widget.FrameLayout frame = new android.widget.FrameLayout(this);
            frame.setBackgroundColor(Color.rgb(16, 43, 73));
            frame.addView(webView);
            frame.setOnApplyWindowInsetsListener((v, insets) -> {
                android.graphics.Insets safe = insets.getInsets(
                        android.view.WindowInsets.Type.systemBars()
                        | android.view.WindowInsets.Type.displayCutout()
                        | android.view.WindowInsets.Type.ime());
                v.setPadding(safe.left, safe.top, safe.right, safe.bottom);
                return insets;
            });
            setContentView(frame);
        } else {
            setContentView(webView);
        }
        webView.loadUrl(START_URL);
    }

    private boolean handleNavigation(Uri uri) {
        if (uri == null) return true;
        String scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase(Locale.ROOT);
        if ("file".equals(scheme) && uri.getPath() != null
                && uri.getPath().startsWith("/android_asset/")) {
            return false;
        }
        if ("http".equals(scheme) || "https".equals(scheme)) {
            try {
                Intent intent = new Intent(Intent.ACTION_VIEW, uri);
                startActivity(intent);
            } catch (Exception e) {
                Toast.makeText(this, "无法打开链接：" + e.getMessage(), Toast.LENGTH_SHORT).show();
            }
        }
        return true;
    }

    private boolean showFileChooser(ValueCallback<Uri[]> callback, WebChromeClient.FileChooserParams params) {
        if (filePathCallback != null) filePathCallback.onReceiveValue(null);
        filePathCallback = callback;
        cameraPhotoUri = null;

        try {
            String[] mimeTypes = resolveMimeTypes(params == null ? null : params.getAcceptTypes());
            String mainMime = mimeTypes.length == 1 ? mimeTypes[0] : "*/*";

            Intent openIntent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            openIntent.addCategory(Intent.CATEGORY_OPENABLE);
            openIntent.setType(mainMime);
            if (mimeTypes.length > 1) openIntent.putExtra(Intent.EXTRA_MIME_TYPES, mimeTypes);
            openIntent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);

            Intent chooser = Intent.createChooser(openIntent, "选择文件或拍照");
            if (acceptsImages(mimeTypes)) {
                Intent cameraIntent = createCameraIntent();
                if (cameraIntent != null) {
                    chooser.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[]{cameraIntent});
                }
            }
            startActivityForResult(chooser, REQUEST_FILE_CHOOSER);
            return true;
        } catch (Exception e) {
            Log.e(TAG, "Unable to open file chooser", e);
            if (filePathCallback != null) filePathCallback.onReceiveValue(null);
            filePathCallback = null;
            Toast.makeText(this, "无法打开文件选择器：" + e.getMessage(), Toast.LENGTH_LONG).show();
            return false;
        }
    }

    private String[] resolveMimeTypes(String[] accepts) {
        Set<String> result = new LinkedHashSet<>();
        if (accepts != null) {
            for (String accept : accepts) {
                if (accept == null) continue;
                for (String raw : accept.split(",")) {
                    String value = raw.trim().toLowerCase(Locale.ROOT);
                    if (value.isEmpty()) continue;
                    if (value.startsWith(".")) {
                        if (value.endsWith(".csv")) result.add("text/csv");
                        else if (value.endsWith(".json")) result.add("application/json");
                        else if (value.endsWith(".txt")) result.add("text/plain");
                        else result.add("*/*");
                    } else if (value.contains("/")) {
                        result.add(value);
                    }
                }
            }
        }
        if (result.isEmpty()) result.add("*/*");
        return result.toArray(new String[0]);
    }

    private boolean acceptsImages(String[] mimeTypes) {
        for (String mime : mimeTypes) {
            if ("*/*".equals(mime) || mime.startsWith("image/")) return true;
        }
        return false;
    }

    private Intent createCameraIntent() {
        Intent intent = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
        if (intent.resolveActivity(getPackageManager()) == null) return null;
        try {
            File cameraDir = new File(getCacheDir(), "camera");
            if (!cameraDir.exists() && !cameraDir.mkdirs()) return null;
            File photo = File.createTempFile("dualcolor_", ".jpg", cameraDir);
            cameraPhotoUri = FileProvider.getUriForFile(
                    this, getPackageName() + ".fileprovider", photo);
            intent.putExtra(MediaStore.EXTRA_OUTPUT, cameraPhotoUri);
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
            intent.setClipData(ClipData.newRawUri("camera-photo", cameraPhotoUri));
            return intent;
        } catch (Exception e) {
            Log.e(TAG, "Unable to prepare camera output", e);
            cameraPhotoUri = null;
            return null;
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, @Nullable Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_FILE_CHOOSER) {
            Uri result = null;
            if (resultCode == RESULT_OK) {
                if (data != null) result = data.getData();
                if (result == null) result = cameraPhotoUri;
            }
            if (filePathCallback != null) {
                filePathCallback.onReceiveValue(result == null ? null : new Uri[]{result});
                filePathCallback = null;
            }
            cameraPhotoUri = null;
            return;
        }

        if (requestCode == REQUEST_CREATE_DOCUMENT) {
            if (resultCode == RESULT_OK && data != null && data.getData() != null) {
                writeExport(data.getData());
            } else {
                clearPendingExport();
                Toast.makeText(this, "已取消导出", Toast.LENGTH_SHORT).show();
            }
        }
    }

    private void writeExport(Uri uri) {
        try (OutputStream out = getContentResolver().openOutputStream(uri, "wt")) {
            if (out == null) throw new IllegalStateException("无法创建文件");
            out.write((pendingExportContent == null ? "" : pendingExportContent).getBytes(StandardCharsets.UTF_8));
            Toast.makeText(this, "文件已导出", Toast.LENGTH_LONG).show();
        } catch (Exception e) {
            Toast.makeText(this, "导出失败：" + e.getMessage(), Toast.LENGTH_LONG).show();
        } finally {
            clearPendingExport();
        }
    }

    private void clearPendingExport() {
        pendingExportName = null;
        pendingExportMime = null;
        pendingExportContent = null;
    }

    private void beginExport(String name, String mime, String content) {
        pendingExportName = (name == null || name.trim().isEmpty()) ? "dualcolor-export.txt" : name;
        pendingExportMime = (mime == null || mime.trim().isEmpty()) ? "application/octet-stream" : mime.split(";", 2)[0].trim();
        pendingExportContent = content == null ? "" : content;
        try {
            Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType(pendingExportMime);
            intent.putExtra(Intent.EXTRA_TITLE, pendingExportName);
            startActivityForResult(intent, REQUEST_CREATE_DOCUMENT);
        } catch (Exception e) {
            clearPendingExport();
            Toast.makeText(this, "无法打开保存位置：" + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    public class AndroidBridge {
        @JavascriptInterface
        public void saveTextFile(String filename, String mimeType, String content) {
            runOnUiThread(() -> beginExport(filename, mimeType, content));
        }

        @JavascriptInterface
        public String readClipboard() {
            try {
                ClipboardManager clipboard = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
                if (clipboard == null || !clipboard.hasPrimaryClip()) return "";
                ClipData clip = clipboard.getPrimaryClip();
                if (clip == null || clip.getItemCount() == 0) return "";
                CharSequence value = clip.getItemAt(0).coerceToText(MainActivity.this);
                return value == null ? "" : value.toString();
            } catch (Exception e) {
                Log.w(TAG, "Clipboard read failed", e);
                return "";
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
    protected void onPause() {
        if (webView != null) webView.onPause();
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null) webView.onResume();
    }

    @Override
    protected void onDestroy() {
        if (filePathCallback != null) {
            filePathCallback.onReceiveValue(null);
            filePathCallback = null;
        }
        if (webView != null) {
            webView.stopLoading();
            webView.removeJavascriptInterface("AndroidBridge");
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }
}
