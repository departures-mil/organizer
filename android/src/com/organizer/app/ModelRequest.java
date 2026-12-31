package com.organizer.app;

import android.webkit.WebView;
import org.json.JSONObject;
import javax.net.ssl.HttpsURLConnection;
import java.net.URL;
import java.io.InputStream;
import java.io.ByteArrayOutputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

public final class ModelRequest {
    public static void send(final WebView view, final String id, final String account, final String body) {
        new Thread(new Runnable() { public void run() {
            HttpsURLConnection connection = null;
            String result = "";
            try {
                String key = ModelCredentials.read(view.getContext(), account);
                if (key.isEmpty()) throw new java.io.IOException();
                connection = (HttpsURLConnection) new URL("https://api.blackrock.build/v1/chat/completions").openConnection();
                connection.setInstanceFollowRedirects(false);
                connection.setConnectTimeout(8000);
                connection.setReadTimeout(15000);
                connection.setDoOutput(true);
                connection.setRequestMethod("POST");
                connection.setRequestProperty("Authorization", "Bearer " + key);
                connection.setRequestProperty("Content-Type", "application/json");
                try (OutputStream stream = connection.getOutputStream()) {
                    stream.write(body.getBytes(StandardCharsets.UTF_8));
                }
                if (connection.getResponseCode() == 200) {
                    try (InputStream stream = connection.getInputStream()) {
                        ByteArrayOutputStream data = new ByteArrayOutputStream();
                        byte[] buffer = new byte[4096];
                        int size;
                        while ((size = stream.read(buffer)) != -1) {
                            if (data.size() + size > 65536) throw new java.io.IOException();
                            data.write(buffer, 0, size);
                        }
                        result = data.toString("UTF-8");
                    }
                }
            } catch (Exception ignored) {
                // Offline rules remain available when the provider is unavailable.
            } finally {
                if (connection != null) connection.disconnect();
            }
            final String js = "window.mobileModelResult(" + JSONObject.quote(id) + "," + JSONObject.quote(result) + ")";
            view.post(new Runnable() { public void run() { view.evaluateJavascript(js, null); }});
        }}).start();
    }
}
