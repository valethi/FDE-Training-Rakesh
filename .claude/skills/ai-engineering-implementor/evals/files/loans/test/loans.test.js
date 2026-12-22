import assert from "node:assert/strict";
import test from "node:test";
import { borrow, giveBack } from "../src/loans.js";
import { createStore } from "../src/store.js";

function setup() {
  const store = createStore();
  store.books.set("b1", { title: "Emma" });
  return store;
}

test("borrows a book for 21 days", () => {
  const result = borrow(setup(), { memberId: "m1", bookId: "b1", today: "2026-03-02" });
  assert.equal(result.value.due, "2026-03-23");
});

test("moves a Sunday due date to Monday", () => {
  const result = borrow(setup(), { memberId: "m1", bookId: "b1", today: "2026-03-01" });
  assert.equal(result.value.due, "2026-03-23");
});

test("refuses a book that is on loan", () => {
  const store = setup();
  borrow(store, { memberId: "m1", bookId: "b1", today: "2026-03-02" });
  assert.equal(borrow(store, { memberId: "m2", bookId: "b1", today: "2026-03-03" }).code, "unavailable");
});

test("ends a loan once", () => {
  const store = setup();
  const { value } = borrow(store, { memberId: "m1", bookId: "b1", today: "2026-03-02" });
  assert.equal(giveBack(store, { loanId: value.id, today: "2026-03-05" }).ok, true);
  assert.equal(giveBack(store, { loanId: value.id, today: "2026-03-06" }).code, "already_returned");
});
