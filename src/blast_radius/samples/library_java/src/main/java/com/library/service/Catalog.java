package com.library.service;

import com.library.model.Book;
import java.util.HashMap;
import java.util.Map;

public class Catalog {
    private final Map<String, Book> books = new HashMap<>();
    public void add(Book b) { books.put(b.getIsbn(), b); }
    public Book find(String isbn) { return books.get(isbn); }
}
