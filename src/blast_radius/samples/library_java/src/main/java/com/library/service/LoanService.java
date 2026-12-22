package com.library.service;

import com.library.model.Book;
import com.library.model.Member;

public class LoanService {
    private final Catalog catalog;
    public LoanService(Catalog catalog) { this.catalog = catalog; }

    public boolean lend(Member m, String isbn) {
        Book b = catalog.find(isbn);
        if (b == null || b.isOnLoan()) return false;
        b.setOnLoan(true);
        return LoanRules.allowed(m);
    }
}
