package com.library.service;

import com.library.model.Book;
import com.library.model.Member;

class LoanServiceTest {
    void lendsAvailableBook() {
        Catalog c = new Catalog();
        c.add(new Book("1"));
        new LoanService(c).lend(new Member("ann"), "1");
    }
}
