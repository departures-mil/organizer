package com.organizer.app;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.AtomicFile;
import android.util.Base64;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class ModelCredentials {
    private static final String ALIAS = "model.api.blackrock.build";
    private static AtomicFile file(Context context, String account) throws Exception {
        if (account == null || account.trim().isEmpty() || account.length() > 200) throw new IllegalArgumentException();
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(account.trim().getBytes(StandardCharsets.UTF_8));
        return new AtomicFile(new File(context.getNoBackupFilesDir(), ALIAS + "." +
            Base64.encodeToString(digest, Base64.URL_SAFE | Base64.NO_WRAP | Base64.NO_PADDING)));
    }
    private static SecretKey key() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if (store.containsAlias(ALIAS)) return (SecretKey)store.getKey(ALIAS, null);
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return generator.generateKey();
    }
    public static synchronized boolean save(Context context, String account, String credential) {
        try {
            AtomicFile target = file(context, account);
            if (credential.isEmpty()) { target.delete(); return true; }
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, key());
            byte[] encrypted = cipher.doFinal(credential.getBytes(StandardCharsets.UTF_8));
            FileOutputStream output = target.startWrite();
            try {
                output.write(cipher.getIV());
                output.write(encrypted);
                target.finishWrite(output);
            } catch (Exception error) { target.failWrite(output); return false; }
            return true;
        } catch (Exception error) { return false; }
    }
    static synchronized String read(Context context, String account) {
        try {
            byte[] bytes = file(context, account).readFully();
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, Arrays.copyOf(bytes, 12)));
            return new String(cipher.doFinal(bytes, 12, bytes.length - 12), StandardCharsets.UTF_8);
        } catch (Exception error) { return ""; }
    }
    public static boolean has(Context context, String account) { return !read(context, account).isEmpty(); }
}
