package com.library.web;

import com.library.model.Member;
import com.library.service.Catalog;
import com.library.service.LoanService;

public class LoanController {
    private final LoanService loans = new LoanService(new Catalog());
    public String borrow(String who, String isbn) {
        return loans.lend(new Member(who), isbn) ? "ok" : "refused";
    }
}
