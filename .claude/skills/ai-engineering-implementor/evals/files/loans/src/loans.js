import { dueDate } from "./dates.js";
import { fail, ok } from "./result.js";

const LOAN_DAYS = 21;

export function borrow(store, { memberId, bookId, today }) {
  const book = store.books.get(bookId);
  if (!book) return fail("not_found", "Book not found.");
  if (store.loans.some((l) => l.bookId === bookId && !l.returnedOn)) {
    return fail("unavailable", "This book is on loan.");
  }
  const loan = { id: store.nextId++, memberId, bookId, due: dueDate(today, LOAN_DAYS), returnedOn: null };
  store.loans.push(loan);
  return ok(loan);
}

export function giveBack(store, { loanId, today }) {
  const loan = store.loans.find((l) => l.id === loanId);
  if (!loan) return fail("not_found", "Loan not found.");
  if (loan.returnedOn) return fail("already_returned", "This loan has ended.");
  loan.returnedOn = today;
  return ok(loan);
}
