# Jirathon Bug List

- **BUG-101**: Login always fails even with correct password.
- **BUG-102**: Passwords are stored in plain text, not hashed.
- **BUG-103**: Placing an order does not reduce inventory quantity.
- **BUG-104**: Orders can be placed for more items than are in stock.
- **BUG-105**: Inventory auto-save may corrupt data due to concurrency/threading issue.
- **BUG-106**: Dashboard route returns orders instead of inventory.
- **BUG-107**: Analytics miscalculates top-selling items (does not sum quantities).
- **BUG-108**: Error handling missing for edge cases (e.g., negative inventory, invalid input).
