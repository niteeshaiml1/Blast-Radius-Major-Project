package com.library.service;

import com.library.model.Member;

final class LoanRules {
    static boolean allowed(Member m) { return m.getName() != null; }
}
