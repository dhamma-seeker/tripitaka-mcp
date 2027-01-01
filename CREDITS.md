# 🙏 Credits & Acknowledgments

The **Tripitaka MCP** project could not exist without the kindness and diligence of the teachers, compilers, translators, and communities who have lovingly prepared the Tipiṭaka and Dhamma materials for anyone wishing to study them.

With respect and anumodanā to everyone and every source listed below.

---

## 📚 Primary Data Sources

### 1. Dictionary of Buddhism (พจนานุกรมพุทธศาสน์ ฉบับประมวลศัพท์)

**Compiled by**: Somdet Phra Buddhaghosacariya (P. A. Payutto)
**Published by**: Wat Nyanavesakavan
**License**: Dhamma Dāna — non-commercial only

- Official source: [watnyanaves.net](https://www.watnyanaves.net)
- Online edition: [84000.org](https://84000.org)
- The data in this repo was scraped from: `tripitaka-online.blogspot.com`

This project is deeply indebted to the work of Somdet Phra Buddhaghosacariya,
and carries it forward with the utmost respect, striving to preserve the content
as faithfully as possible in the spirit of Dhamma Dāna.

**For formal citation**, please use the latest printed edition
(as of 2026, the 35th printing).

### 2. SuttaCentral bilara-data

**Maintained by**: the SuttaCentral community
**License**: [CC0 1.0 Universal (Public Domain Dedication)](https://creativecommons.org/publicdomain/zero/1.0/)

- Repository: [github.com/suttacentral/bilara-data](https://github.com/suttacentral/bilara-data)
- Website: [suttacentral.net](https://suttacentral.net)

Thanks to the SuttaCentral community for producing the digital Tipiṭaka
with segment-level alignment between the Pāli and its translations —
this is what makes Dictionary Bridge and Translation Comparison possible.

#### SuttaCentral parallels

`get_parallels` uses the parallels table from [github.com/suttacentral/sc-data](https://github.com/suttacentral/sc-data),
the work of many scholars, and the verse numbering in `bilara-data`. SuttaCentral's
[licensing page](https://suttacentral.net/licensing) treats information on parallels as
reference data outside the scope of copyright.

### 3. Thai Translations (CC0)

**Translators**:
- **Ven. Dhīranando (Dhiranandi)** — portions of the Thai translation
- **Ajahn Jayasāro** — portions of the Thai translation

**License**: CC0 1.0 (via the SuttaCentral project)

With anumodanā to both venerables for rendering the suttas into accessible Thai and releasing them freely.

### 4. English Dictionaries

#### Pali Text Society Dictionary (PTS)
**Compiled by**: T. W. Rhys Davids & William Stede
**License**: Public Domain
**Source**: [palitextsociety.org](https://www.palitextsociety.org)

#### Dictionary of Pali Proper Names (DPPN)
**Compiled by**: G. P. Malalasekera
**License**: Public Domain
**Source**: [palikanon.com](https://www.palikanon.com/english/pali_names/dic_idx.html)

#### A Buddhist Dictionary
**Compiled by**: Bhikkhu Dhammika
**License**: Creative Commons
**Source**: [bhantedhammika.net](https://www.bhantedhammika.net)

---

## 🛠️ Software & Libraries

This project is built on the following open-source software:

- **[FastMCP](https://github.com/jlowin/fastmcp)** — MCP Server framework
- **[PostgreSQL](https://www.postgresql.org)** — primary database
- **[pgvector](https://github.com/pgvector/pgvector)** — vector similarity extension
- **[sentence-transformers](https://www.sbert.net)** — embedding generation
- **[Hugging Face](https://huggingface.co)** — model hosting & distribution
- **[Docker](https://www.docker.com)** — containerization
- **[Terraform](https://www.terraform.io)** — infrastructure as code

---

## 🌐 Infrastructure

- **Cloud VPS provider** — hosting for the public instance
- **CDN / reverse proxy provider** — TLS, caching, DDoS protection
- **[GitHub](https://github.com)** — code hosting
- **[Hugging Face Datasets](https://huggingface.co/datasets)** — data distribution

---

## 💛 Personal Thanks

With gratitude to all the teachers who have shared the Dhamma,
to the friends who tested and gave feedback during development,
and to every future contributor who helps carry this project forward.

**[Dhamma.Gift](https://github.com/dhammagift)** — for sharing the grep/regex
patterns that detect the canon's own definitional formulas ("Katamañca ...
ayaṁ vuccati", adhivacana, Vinaya "nāma"), contributed in
[GitHub issue #4](https://github.com/dhamma-seeker/tripitaka-mcp/issues/4)
and built into the `define_from_suttas` tool.

---

## 🤝 Become a Contributor

If you'd like to help support this project:

- **Report bugs / errors**: [GitHub Issues](https://github.com/dhamma-seeker/tripitaka-mcp/issues)
- **Improve translations**: pull requests welcome
- **Add new dictionaries**: help expand license-compatible dictionary sources
- **Translate UI**: help translate the documentation into other languages
- **Share**: spread the word to others interested in the Dhamma

For contributor guidelines, see `CONTRIBUTING.md`.

---

## 📜 Disclaimer

> This project does not represent Wat Nyanavesakavan, SuttaCentral,
> any translator, or any publisher.
> The maintainer is solely responsible for assembling and operating this system.
>
> Any errors in scraping, OCR, alignment, or presentation
> are the maintainer's responsibility — not that of the original compilers or sources.

---

**Sādhu sādhu sādhu 🙏**

May the merit arising from the sharing of this Dhamma
bring benefit and happiness to all beings without exception.
