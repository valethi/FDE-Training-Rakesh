export const createStore = () => ({
  nextId: 1,
  books: new Map(),
  loans: [],
  reservations: [], // { bookId, memberId }
});
