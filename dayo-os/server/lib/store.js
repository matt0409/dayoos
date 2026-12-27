'use strict';
// Small JSON file store. Writes are atomic (temp file + rename) and the file
// is created with owner-only permissions. Account data inside it is encrypted;
// passwords are stored only as scrypt hashes. Swap this for a database later.
const fs = require('node:fs');

class Store {
  constructor(file) {
    this.file = file;
    if (fs.existsSync(file)) {
      this.db = JSON.parse(fs.readFileSync(file, 'utf8'));
    } else {
      this.db = { version: 1, users: {}, sessions: {}, data: {}, events: {} };
    }
  }

  save() {
    const tmp = `${this.file}.${process.pid}.tmp`;
    fs.writeFileSync(tmp, JSON.stringify(this.db), { mode: 0o600 });
    fs.renameSync(tmp, this.file);
  }
}

module.exports = { Store };
