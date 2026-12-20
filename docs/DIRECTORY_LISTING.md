# Claude Connectors Directory: ร่าง listing

ข้อความสำหรับกรอกใน https://claude.ai/directory/manage (Submit new → MCP connector)
ช่องที่เป็นภาษาอังกฤษให้ copy ไปวางได้เลย ความยาวตรวจแล้วว่าไม่เกินที่ฟอร์มกำหนด

## Connection

- Server URL: `https://mcp.tripitaka-mcp.com/mcp` (Streamable HTTP)
- Authentication requirement: none (public data, ไม่มีบัญชีผู้ใช้)

## Listing

Server name (≤100):

```
Tripitaka MCP
```

One-liner (≤200):

```
The whole Pāli Tipiṭaka with English translations: verbatim quotes, never invented, each linked to the source passage so anyone can check it in context.
```

Description (≤2000):

```
Tripitaka MCP gives Claude the full Pāli Canon: all three baskets (Sutta, Vinaya, Abhidhamma), about 444,000 segments at parity with SuttaCentral. Suttas and the Vinaya come with English from bilara-data's translators (Bhikkhu Sujato, Bhikkhu Brahmali and others). The Abhidhamma is Pāli only, as upstream has no English for it.

Real quotes, not remembered ones. Claude quotes the Pāli and English word for word from the texts, and every quote carries a link to a bilingual reader that opens the exact segment, so the reader can verify it in one click.

Check a quote before you repeat it. Verify Quote tells you whether a line from a talk, a book or a meme is actually in the canon, where, and if not, the closest passage that is.

Counts you can trust. Survey Corpus returns an exact total with a per-basket breakdown, so claims such as "this word appears N times" or "this teaching is (not) in the Vinaya" are backed by a search, not a guess.

Search by keyword, by meaning (semantic) or both (hybrid). Compare translations segment by segment. Look up Pāli words in 20,000+ dictionary entries (PTS, DPPN, Nyanatiloka, P. A. Payutto), or let the analyzer find the stem of an inflected form. Generate academic citations.

Free and offered as Dhamma Dāna. No account, no sign-in, no cookies, no tracking. All tools are read-only. Open source (MIT) and self-hostable.
```

Categories (1–5): Education, Research (เลือกจากที่ฟอร์มมีให้ที่ใกล้ที่สุด)

- Documentation URL: `https://tripitaka-mcp.com/install/`
- Privacy policy URL: `https://tripitaka-mcp.com/privacy/`
- Support contact: `https://github.com/dhamma-seeker/tripitaka-mcp/issues`
- Icon: `site/favicon-512.png`
- Slug (เปลี่ยนไม่ได้หลัง publish): `tripitaka-mcp`

## Use cases

Reads or writes: reads only. Prerequisites: none.

Example prompts (นโยบายข้อ 3.E ต้องมีอย่างน้อยสาม):

1. `Did the Buddha really say "Holding on to anger is like drinking poison"? Check it against the canon.`
2. `What does the Satipaṭṭhāna Sutta say about mindfulness of breathing? Quote the Pāli and English.`
3. `How many times does Kusinārā appear in the Tipiṭaka, and in which baskets?`
4. `Find suttas where the Buddha teaches how to deal with anger, and quote the key passages.`

## Company

- Company name: Dhamma Seeker (หรือชื่อที่ต้องการให้ขึ้นเป็น Developer)
- Website: `https://tripitaka-mcp.com`
- Primary contact: อีเมลของผู้ดูแล (กรอกเองในพอร์ทัล)

## Data handling

- Underlying API: ของเราเอง (own and operate mcp.tripitaka-mcp.com)
- Personal health data: no. Sponsored content: no.
