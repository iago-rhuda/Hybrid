# Typed Graph Specification (HAL-First Model)

This document defines the updated **Typed Property Graph** structure (with **HAL Open Science** as the base model and **HAL Domain Hierarchy**), presented in **two complete versions**:

1. **Official Version (Complete Schema)** — all classes, relationships, real API attributes, and exact source provenance.
2. **Practical Version (ToICar — `ANR-21-CE33-0012`)** — the exact same structure with every attribute replaced by **real live data** retrieved from HAL, OpenAlex, OpenAIRE, and ROR v2, preserving attribute provenance.

> Interactive visual version (with toggle between Official Schema and Practical ToICar Real Data): [official_vs_toicar_diagram.html](official_vs_toicar_diagram.html) (also served at `http://127.0.0.1:8000/official`).

---

## Graph Topology (Classes & Relationships)

```text
Research Product
 ├── Data        -[:subClassOf]-> Research Product
 ├── Software    -[:subClassOf]-> Research Product
 └── Publication -[:subClassOf]-> Research Product
      ├── Patent          -[:subClassOf]-> Publication
      ├── Journal Article -[:subClassOf]-> Publication   | -[:publishedIn]-> Journal
      ├── Conference Paper-[:subClassOf]-> Publication   | -[:presentedAt]-> Conference
      └── Book Chapter    -[:subClassOf]-> Publication   | -[:partOf]->      Book

Organization
 ├── Company        -[:subClassOf]-> Organization
 ├── University     -[:subClassOf]-> Organization
 ├── Laboratory     -[:subClassOf]-> Organization  &  -[:associatedWith]-> Organization
 └── Funding Agency -[:subClassOf]-> Organization

Core Relations:
- (Grant)             -[:awardsOrganization]-> (Organization)
- (Grant)             -[:fundsProject]->       (Project)
- (Organization)      -[:hasProject]->         (Project)
- (Organization)      -[:hasDomain]->          (Domain)
- (Organization)      -[:hasMember]->          (Person)
- (Project)           -[:hasDomain]->          (Domain)
- (Project)           -[:hasPublication]->     (Publication)
- (Publication)       -[:hasAuthor]->          (Person - Affiliation)
- (Publication)       -[:hasDomain]->          (Domain)
- (Person - Affiliation)-[:hasPerson]->        (Person)
- (Person)            -[:hasResearchDomain]->  (Domain)
- (Domain)            -[:subDomainOf]->        (Domain)   [HAL Domain Hierarchy]
```

---

## Version 1 — Official Schema (Real Attributes & Source Provenance)

| Class | Attribute | Type | Source | Official API Field |
| :--- | :--- | :--- | :---: | :--- |
| **Research Product** | `id`, `title`, `publicationDate`, `uri` | `STRING / DATE` | `HAL` | `halId_s`, `title_s[0]`, `publicationDate_s`, `uri_s` |
| **Data** | `datasetId`, `doi`, `repository` | `STRING` | `OAIRE` | `researchProducts[type='dataset'].id`, `pids[doi]`, `hostedBy` |
| **Software** | `halId`, `swhid`, `codeRepository` | `STRING` | `HAL` | `halId_s`, `swhidId_s`, `softCodeRepository_s` |
| **Publication** | `halId`, `doi`, `title`, `publicationDate`, `keywords`, `language` | `STRING / DATE / LIST` | `HAL` | `halId_s`, `doiId_s`, `title_s[0]`, `publicationDate_s`, `keyword_s[]`, `language_s[0]` |
| **Publication** | `citationCount` | `INT` | `OALEX` | `/works -> cited_by_count` |
| **Journal Article** | `halId`, `docType='ART'`, `doi`, `domainCode` | `STRING` | `HAL` | `halId_s`, `docType_s`, `doiId_s`, `domainAllCode_s` |
| **Journal** | `title`, `issn`, `eissn`, `publisher` | `STRING` | `HAL` | `journalTitle_s`, `journalIssn_s`, `journalEissn_s`, `journalPublisher_s` |
| **Conference Paper** | `halId`, `docType='COMM'`, `doi`, `domainCode` | `STRING` | `HAL` | `halId_s`, `docType_s`, `doiId_s`, `domainAllCode_s` |
| **Conference** | `title`, `startDate`, `endDate`, `country` | `STRING / DATE` | `HAL` | `conferenceTitle_s`, `conferenceStartDate_s`, `conferenceEndDate_s`, `country_s` |
| **Book Chapter** | `halId`, `docType='COUV'`, `doi` | `STRING` | `HAL` | `halId_s`, `docType_s`, `doiId_s` |
| **Book** | `title`, `isbn`, `publisher` | `STRING` | `HAL` | `bookTitle_s`, `isbn_s`, `publisher_s` |
| **Patent** | `patentId`, `title`, `applicationDate`, `cpcClass` | `STRING / DATE` | `SCANR` | `scanr-patents -> id`, `title`, `date`, `classifications[]` |
| **Project** | `halProjectId`, `reference`, `acronym`, `titleFr` | `INT / STRING` | `HAL` | `anrProjectId_i`, `anrProjectReference_s`, `anrProjectAcronym_s`, `anrProjectTitle_s` |
| **Project** | `titleEn` | `STRING` | `OAIRE` | `search/projects -> title` |
| **Grant** | `reference`, `callAcronym` | `STRING` | `HAL` | `anrProjectReference_s`, `anrProjectCallAcronym_s` |
| **Grant** | `openalexAwardId`, `amount`, `startDate` | `STRING / DOUBLE / DATE` | `OALEX` | `/awards -> id`, `amount`, `start_date` |
| **Organization** | `halStructId` | `INT` | `HAL` | `structId_i` |
| **Organization** | `rorId`, `name`, `city`, `country`, `status` | `STRING` | `ROR` | `/v2/organizations -> id`, `names[ror_display]`, `locations[]`, `status` |
| **University** | `halStructId`, `acronym` / `name`, `rorId` | `INT / STRING` | `HAL` / `ROR` | `structId_i`, `structAcronym_s` / `names[ror_display]`, `id` |
| **Laboratory** | `halStructId`, `name`, `code`, `type` / `rorId` | `INT / STRING` | `HAL` / `ROR` | `structId_i`, `structName_s`, `structCode_s`, `structType_s` / `id` |
| **Company** | `rorId`, `name` / `siren` | `STRING` | `ROR` / `SCANR` | `id`, `names[ror_display]` / `ids[type='siren']` |
| **Funding Agency** | `name`, `acronym`, `rorId`, `country` | `STRING` | `ROR` | `names[ror_display]`, `names[acronym]`, `id`, `locations[].country_code` |
| **Domain (HAL)** | `code`, `levelCode`, `labelFr`, `parentDomain` | `STRING` | `HAL` | `domainAllCode_s`, `domain_s` (`0.*` ← `1.*`) |
| **Domain (HAL)** | `oalexTopic` *(cross-mapping)* | `STRING` | `OALEX` | `/works -> topics[0].display_name` |
| **Person - Affiliation** | `affiliationId` | `STRING` | `DER` | `sha256(pub, person, org)` |
| **Person - Affiliation** | **`role`** (`'leader'` \| `'member'`) | `ENUM` | `OALEX` | `awards.lead_investigator ? 'leader' : 'member'` |
| **Person - Affiliation** | `affiliationDate`, `authorRank`, `structId` | `DATE / INT` | `HAL` | `publicationDate_s`, index in `authFullName_s`, `structId_i` |
| **Person** | `idHal`, `fullName`, `firstName`, `lastName` | `STRING` | `HAL` | `authIdHal_s`, `authFullName_s`, `authFirstName_s`, `authLastName_s` |
| **Person** | `orcid` | `STRING` | `OALEX` | `authorships[].author.orcid` |

---

## Version 2 — Practical Example: ToICar (`ANR-21-CE33-0012`, Real Data)

| Class | Attribute | Real Value (ToICar) | Source |
| :--- | :--- | :--- | :---: |
| **Project** | `halProjectId` | `57148` | `HAL` |
| **Project** | `reference` | `ANR-21-CE33-0012` | `HAL` |
| **Project** | `acronym` | `ToICar` | `HAL` |
| **Project** | `titleFr` | *Vers une intégrité collaborative pour une meilleure autonomie d'un système multi-robot* | `HAL` |
| **Project** | `titleEn` | *Towards Collaborative Integrity for improved autonomy of a multi-robot system* | `OAIRE` |
| **Grant** | `reference` | `ANR-21-CE33-0012` | `HAL` |
| **Grant** | `openalexAwardId` | `G3527574243` | `OALEX` |
| **Grant** | `callAcronym` | `AAPG2021` | `HAL` |
| **Grant** | `amount` | `304 640,00 EUR` | `OALEX` |
| **Grant** | `startDate` | `2022-03-01` | `OALEX` |
| **Journal Article** | `halId` | `hal-05534643` (`docid: 5535901`, `docType: ART`) | `HAL` |
| **Journal Article** | `doi` | `10.1016/j.robot.2026.105402` | `HAL` |
| **Journal Article** | `title` | *Fault tolerant decentralized collaboration for simultaneous localization and prior map update with stable 2D features* | `HAL` |
| **Journal Article** | `publicationDate` | `2026-02-28` | `HAL` |
| **Journal Article** | `citationCount` | `1` | `OALEX` |
| **Journal** | `title` / `publisher` | *Robotics and Autonomous Systems* / `Elsevier` (`ISSN 0921-8890`, `eISSN 1872-793X`) | `HAL` |
| **Conference Paper** | `halId` / `doi` | `hal-04680126` (`docType: COMM`) / `10.1109/IROS58592.2024.10801783` | `HAL` |
| **Conference** | `title` / dates | *IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS 2024)* (`2024-10-14` → `2024-10-18`) | `HAL` |
| **Domain (HAL)** | `1.spi.auto` → `0.spi` | `Automatique / Robotique` —`[:subDomainOf]`→ `Sciences de l'ingénieur [physics]` | `HAL` |
| **Domain (HAL)** | `1.info.info-rb` → `0.info` | `Robotique [cs.RO]` —`[:subDomainOf]`→ `Informatique [cs]` | `HAL` |
| **University** | `UTC` | `structId: 93027`, `acronym: UTC` (`HAL`) \| `https://ror.org/04y5kwa70`, `Compiègne / FR` (`ROR`) | `HAL` + `ROR` |
| **Laboratory** | `Heudiasyc` | `structId: 389870`, `code: UMR7253`, `type: laboratory` (`HAL`) \| `https://ror.org/0075hvk77` (`ROR`) → `associatedWith` UTC & CNRS | `HAL` + `ROR` |
| **Funding Agency** | `ANR` | `Agence Nationale de la Recherche`, `acronym: ANR`, `https://ror.org/00rbzpz17`, `FR` | `ROR` |
| **Person - Affiliation** | **`role`** (Leader) | **`leader`** — `Joelle Al Hage` (`affiliationDate: 2026-02-28`, `authorRank: 2`, `structId: 389870`) | `OALEX` + `HAL` |
| **Person - Affiliation** | **`role`** (Members) | **`member`** — `Maxime Escourrou` (`authorRank: 1`), `Philippe Bonnifait` (`authorRank: 3`) | `OALEX` + `HAL` |
| **Person** | `Joelle Al Hage` | `idHal: joelleal-hage`, `firstName: Joelle`, `lastName: Al Hage` (`HAL`) \| `orcid: 0000-0002-1958-1592` (`OALEX`) | `HAL` + `OALEX` |
