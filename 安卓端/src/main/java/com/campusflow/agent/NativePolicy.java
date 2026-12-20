package com.campusflow.agent;

import java.util.ArrayList;
import java.util.List;

final class NativePolicy {
    private NativePolicy() { }

    static boolean requestId(String value) {
        return value != null && value.matches("[\\x21-\\x7E]{1,128}");
    }

    static List<String> speechChunks(String text, int limit) {
        if (text == null || text.isEmpty() || text.length() > 32000 || limit < 2) {
            throw new IllegalArgumentException("INVALID_REQUEST");
        }
        ArrayList<String> result = new ArrayList<>();
        int start = 0;
        while (start < text.length()) {
            int end = Math.min(start + limit, text.length());
            if (end < text.length() && Character.isHighSurrogate(text.charAt(end - 1))
                    && Character.isLowSurrogate(text.charAt(end))) end--;
            result.add(text.substring(start, end));
            start = end;
        }
        return result;
    }
}
