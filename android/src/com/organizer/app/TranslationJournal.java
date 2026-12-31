package com.organizer.app;

import android.content.Context;
import android.util.AtomicFile;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

/** Private translation checkpoints survive app updates and are excluded from Android backup. */
final class TranslationJournal {
    private static AtomicFile file(Context context, String scope) {
        String id = UUID.nameUUIDFromBytes(scope.getBytes(StandardCharsets.UTF_8)).toString();
        return new AtomicFile(new File(context.getNoBackupFilesDir(), "translation-" + id));
    }

    static synchronized String read(Context context, String scope) throws IOException {
        AtomicFile file = file(context, scope);
        try { return new String(file.readFully(), StandardCharsets.UTF_8); }
        catch (java.io.FileNotFoundException e) {
            if (file.getBaseFile().exists()) throw e;
            return "";
        }
    }

    static synchronized boolean replace(Context context, String scope, String previous, String value) {
        AtomicFile file = file(context, scope);
        FileOutputStream out = null;
        try {
            if (!read(context, scope).equals(previous)) return false;
            out = file.startWrite();
            out.write(value.getBytes(StandardCharsets.UTF_8));
            file.finishWrite(out);
            return true;
        } catch (IOException e) {
            if (out != null) file.failWrite(out);
            return false;
        }
    }
}
