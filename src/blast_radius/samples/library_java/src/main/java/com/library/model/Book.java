package com.library.model;

public class Book {
    private final String isbn;
    private boolean onLoan;
    public Book(String isbn) { this.isbn = isbn; }
    public String getIsbn() { return isbn; }
    public boolean isOnLoan() { return onLoan; }
    public void setOnLoan(boolean v) { onLoan = v; }
}
