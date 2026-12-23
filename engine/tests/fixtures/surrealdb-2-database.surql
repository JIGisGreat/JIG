-- What surrealdb-2-database/ holds: run by SurrealDB 2.3.10's server over that folder, its root
-- user's password `fixture` (test_database_moving.py).
DEFINE NAMESPACE jig; USE NS jig; DEFINE DATABASE user; DEFINE DATABASE system;
USE NS jig DB user;
DEFINE USER jig_writer ON DATABASE PASSWORD 'old' ROLES OWNER;
DEFINE ANALYZER words TOKENIZERS blank,class FILTERS lowercase,ascii;
DEFINE TABLE notes SCHEMALESS;
DEFINE INDEX notes_text ON notes FIELDS text SEARCH ANALYZER words BM25 HIGHLIGHTS;
DEFINE INDEX notes_near ON notes FIELDS embedding MTREE DIMENSION 3 DIST COSINE;
DEFINE FUNCTION fn::note($k: string) { RETURN type::thing('notes', $k); };
CREATE notes:⟨a\⟩b⟩ SET text = 'Odd key', embedding = [1, 0, 0];
CREATE notes:⟨12⟩ SET text = 'Twelve', embedding = [0, 1, 0], n = 1.5dec, at = d'2025-01-02T03:04:05Z';
CREATE people:tim SET name = 'Tim';
RELATE people:tim->wrote->notes:⟨12⟩ SET at = d'2025-01-01T00:00:00Z';
USE NS jig DB system;
DEFINE ANALYZER chat_words TOKENIZERS blank,class FILTERS lowercase,ascii;
DEFINE TABLE message SCHEMALESS;
DEFINE INDEX message_text ON message FIELDS content SEARCH ANALYZER chat_words BM25;
CREATE chat:first SET title = 'Hello', temporary = false, created = time::now(), updated = time::now();
CREATE message:m1 SET chat = chat:first, seq = 1, role = 'user', content = 'Hello there';
