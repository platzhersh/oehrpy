# CHANGELOG


## v0.21.0 (2026-12-16)

### Features

- **serialization**: Add flat_to_canonical and a FLAT to Canonical converter mode (#133)
  ([#133](https://github.com/platzhersh/oehrpy/pull/133),
  [`1e42bff`](https://github.com/platzhersh/oehrpy/commit/1e42bff12d11453ead0cc04285a040bbf3cb5b7e))


## v0.20.0 (2026-12-06)

### Features

- **validation**: Add line and column to OPT validation issues (#130)
  ([#130](https://github.com/platzhersh/oehrpy/pull/130),
  [`36e95b3`](https://github.com/platzhersh/oehrpy/commit/36e95b3c62da13c00f5c306232ffcf7639888406))


## v0.19.0 (2026-12-06)

### Bug Fixes

- **docker**: Make local ehrbase compose stacks start healthy (#122)
  ([#122](https://github.com/platzhersh/oehrpy/pull/122),
  [`12f2799`](https://github.com/platzhersh/oehrpy/commit/12f2799e7b32fc4c8566935f1cf31163fccbda69))

- **validation**: Fix false positives found by the EHRBase differential run (#126)
  ([#126](https://github.com/platzhersh/oehrpy/pull/126),
  [`e435cbb`](https://github.com/platzhersh/oehrpy/commit/e435cbb54648559dbf54daa20cd28373c2fb5b4d))

- **validation**: Locate term-name warnings, report concept once (#119)
  ([#119](https://github.com/platzhersh/oehrpy/pull/119),
  [`fceb1ac`](https://github.com/platzhersh/oehrpy/commit/fceb1acbe67953b3ad5e0a51327f0e57e505a63f))

- **validation**: Stop flagging renamed clones as duplicate node ids (#123)
  ([#123](https://github.com/platzhersh/oehrpy/pull/123),
  [`698966d`](https://github.com/platzhersh/oehrpy/commit/698966d210bcd8bb334cc9430004b50232a1df28))

### Features

- **validation**: Check OPT attributes and child types against the RM (BMM) (#127)
  ([#127](https://github.com/platzhersh/oehrpy/pull/127),
  [`c8fdf4f`](https://github.com/platzhersh/oehrpy/commit/c8fdf4f6507b5862f26604a71f347f9bc6926c7e))

- **validation**: Check value constraints (ranges, ordinals, units, patterns) (#128)
  ([#128](https://github.com/platzhersh/oehrpy/pull/128),
  [`344b4b2`](https://github.com/platzhersh/oehrpy/commit/344b4b23871c59f7c9803b49085235c742614616))

- **validation**: Report ontology languages that miss translations (#129)
  ([#129](https://github.com/platzhersh/oehrpy/pull/129),
  [`9a52ea9`](https://github.com/platzhersh/oehrpy/commit/9a52ea9dd1fcfbc8a72e650737924377d3a43662))

- **validation**: Validate OPTs against the official OPT 1.4 XSD (#124)
  ([#124](https://github.com/platzhersh/oehrpy/pull/124),
  [`a098354`](https://github.com/platzhersh/oehrpy/commit/a098354bae7ef0e3e69c5b1cff1930b83f9e36d6))

- **website**: Add llms.txt for AI agent discoverability (#120)
  ([#120](https://github.com/platzhersh/oehrpy/pull/120),
  [`6ac22c7`](https://github.com/platzhersh/oehrpy/commit/6ac22c7dd18ac44f51c33c04c96f64dead0cee71))

- **website**: Show line numbers in validator inputs and results (#121)
  ([#121](https://github.com/platzhersh/oehrpy/pull/121),
  [`c90efb9`](https://github.com/platzhersh/oehrpy/commit/c90efb9ea94fe82637fb55292b5c4943c97118d5))

- **website**: Show validator results as a dev-tools style console (#118)
  ([#118](https://github.com/platzhersh/oehrpy/pull/118),
  [`78e02e1`](https://github.com/platzhersh/oehrpy/commit/78e02e1389bb19b2cd1676b8616f8177165043a1))

### Testing

- **validation**: Add EHRBase differential harness for the OPT validator (#125)
  ([#125](https://github.com/platzhersh/oehrpy/pull/125),
  [`f38786f`](https://github.com/platzhersh/oehrpy/commit/f38786f78549f22295e02e1127aaa9da0944525e))


## v0.18.3 (2026-12-04)

### Bug Fixes

- **validation**: Scope flat path term lookups to their archetype (#117)
  ([#117](https://github.com/platzhersh/oehrpy/pull/117),
  [`da6ded8`](https://github.com/platzhersh/oehrpy/commit/da6ded8ce46b5dc1a63f68f91e44a35f2fe6bd86))

- **validation**: Scope terminology bindings to their own archetype (#115)
  ([#115](https://github.com/platzhersh/oehrpy/pull/115),
  [`8e2ceb8`](https://github.com/platzhersh/oehrpy/commit/8e2ceb8eb5daec4fd7b90ff89c3541f248eadb5b))

### Build System

- **deps-dev**: Bump glob from 13.0.6 to 13.0.7 in /vscode-extension (#116)
  ([#116](https://github.com/platzhersh/oehrpy/pull/116),
  [`915964a`](https://github.com/platzhersh/oehrpy/commit/915964a7f5bdd04f13e2324393836ec1318104dd))


## v0.18.2 (2026-12-04)

### Bug Fixes

- **validation**: Accept abstract RM classes as rm_type_name (#114)
  ([#114](https://github.com/platzhersh/oehrpy/pull/114),
  [`6c9c992`](https://github.com/platzhersh/oehrpy/commit/6c9c992d8aa900615ccca5b9beb666bff5de3f2b))

- **validation**: Read standard per-code term_definitions in OPTs (#113)
  ([#113](https://github.com/platzhersh/oehrpy/pull/113),
  [`d204e29`](https://github.com/platzhersh/oehrpy/commit/d204e29fbd53e4b6157aa3391abc86e3e7d48256))

### Build System

- **deps-dev**: Bump cross-spawn from 7.0.6 to 7.1.2 in /vscode-extension (#112)
  ([#112](https://github.com/platzhersh/oehrpy/pull/112),
  [`010907c`](https://github.com/platzhersh/oehrpy/commit/010907c0c063221941413f192e1e5cd2cbf07bd5))


## v0.18.1 (2026-12-04)

### Bug Fixes

- **client**: Send CANONICAL as JSON to EHRBase (#110)
  ([#110](https://github.com/platzhersh/oehrpy/pull/110),
  [`ee493f1`](https://github.com/platzhersh/oehrpy/commit/ee493f15bac166f9f905ce52eabe64da6f284683))

- **validation**: Stop OPT validator hanging on deep templates (#111)
  ([#111](https://github.com/platzhersh/oehrpy/pull/111),
  [`5af06ac`](https://github.com/platzhersh/oehrpy/commit/5af06ac1f90e2a9378b7975684a0506a917163d1))

### Build System

- **deps**: Bump astro from 7.3.5 to 7.4.7 in /website (#104)
  ([#104](https://github.com/platzhersh/oehrpy/pull/104),
  [`fbd8cd1`](https://github.com/platzhersh/oehrpy/commit/fbd8cd113a2c595cded7b9192e03962abea8109a))

- **deps-dev**: Bump qs from 6.15.2 to 6.17.1 in /vscode-extension (#109)
  ([#109](https://github.com/platzhersh/oehrpy/pull/109),
  [`b841a08`](https://github.com/platzhersh/oehrpy/commit/b841a087f50ac1809253e55586f79df06e5cc91a))


## v0.18.0 (2026-11-29)

### Bug Fixes

- Correct flat ctx keys, path validation and composition delete (#107)
  ([#107](https://github.com/platzhersh/oehrpy/pull/107),
  [`277db1c`](https://github.com/platzhersh/oehrpy/commit/277db1c207f78e8acd756b667271cbbe250ee277))

### Build System

- **deps**: Bump sharp from 0.35.4 to 0.35.5 in /website (#95)
  ([#95](https://github.com/platzhersh/oehrpy/pull/95),
  [`4ad6bc8`](https://github.com/platzhersh/oehrpy/commit/4ad6bc8699dddf0e90e1475f04a6bcd64dd3435a))

- **deps**: Bump source-map-js from 1.2.1 to 1.2.2 in /website (#94)
  ([#94](https://github.com/platzhersh/oehrpy/pull/94),
  [`8e2e84e`](https://github.com/platzhersh/oehrpy/commit/8e2e84e2b735d2b554786e2f98875ed9472e7937))

- **deps**: Bump undici from 8.11.2 to 8.12.3 in /website (#99)
  ([#99](https://github.com/platzhersh/oehrpy/pull/99),
  [`18bf690`](https://github.com/platzhersh/oehrpy/commit/18bf690c1010f9741485486da5de0deb178ae507))

- **deps**: Bump vite from 8.3.0 to 8.3.4 in /website (#96)
  ([#96](https://github.com/platzhersh/oehrpy/pull/96),
  [`fa84434`](https://github.com/platzhersh/oehrpy/commit/fa8443471a468e66cdcd89bfb1dc0f985cfb5b02))

- **deps**: Bump zod from 4.6.5 to 4.6.7 in /website (#103)
  ([#103](https://github.com/platzhersh/oehrpy/pull/103),
  [`2e73303`](https://github.com/platzhersh/oehrpy/commit/2e73303e16db98da764ab3e14e1d656196973efc))

- **deps-dev**: Bump fast-uri from 3.1.2 to 3.1.9 in /vscode-extension (#102)
  ([#102](https://github.com/platzhersh/oehrpy/pull/102),
  [`cca1cea`](https://github.com/platzhersh/oehrpy/commit/cca1ceac616bc34cb8551f11cbfe66812d0dec3e))

- **deps-dev**: Bump fast-uri from 3.1.8 to 3.1.9 in /website (#100)
  ([#100](https://github.com/platzhersh/oehrpy/pull/100),
  [`2e65ab3`](https://github.com/platzhersh/oehrpy/commit/2e65ab388b3fcb4375ebb4c107fd1fa95b3cbaee))

- **deps-dev**: Bump markdown-it from 14.3.2 to 14.3.3 in /vscode-extension (#98)
  ([#98](https://github.com/platzhersh/oehrpy/pull/98),
  [`c1a1330`](https://github.com/platzhersh/oehrpy/commit/c1a13309e4c39487f819107d5d522fea17aaa740))

- **deps-dev**: Bump undici from 7.30.0 to 7.30.1 in /vscode-extension (#101)
  ([#101](https://github.com/platzhersh/oehrpy/pull/101),
  [`ceb0d2b`](https://github.com/platzhersh/oehrpy/commit/ceb0d2bfd4144175b189b2a81281dc4f8dc77845))

### Documentation

- Add arc42 architecture documentation (#97) ([#97](https://github.com/platzhersh/oehrpy/pull/97),
  [`f1dfe54`](https://github.com/platzhersh/oehrpy/commit/f1dfe543bae8f43ddbd2772419d4e80ec30dffbf))

### Features

- **serialization**: Add STRUCTURED serializer and FLAT style option (#105)
  ([#105](https://github.com/platzhersh/oehrpy/pull/105),
  [`8b03ab7`](https://github.com/platzhersh/oehrpy/commit/8b03ab71d543fa4e53dbdc67f70234014f9ebe4c))

- **validation**: Add slot filling and duplicate name OPT lint checks (#106)
  ([#106](https://github.com/platzhersh/oehrpy/pull/106),
  [`128cc56`](https://github.com/platzhersh/oehrpy/commit/128cc567ade0c969e98528a9e2af737ffba6d774))

- **website**: Add syntax highlighting to tool inputs (#108)
  ([#108](https://github.com/platzhersh/oehrpy/pull/108),
  [`2069603`](https://github.com/platzhersh/oehrpy/commit/2069603741bbda64e875fad037fe458d09af8812))


## v0.17.0 (2026-10-09)

### Bug Fixes

- **templates**: Set vital signs time via history_origin (#87)
  ([#87](https://github.com/platzhersh/oehrpy/pull/87),
  [`51a3e10`](https://github.com/platzhersh/oehrpy/commit/51a3e105491366e2c75e8daff376d0dc0e0ddac4))

- **website**: Add ico/png favicon fallbacks (#93)
  ([#93](https://github.com/platzhersh/oehrpy/pull/93),
  [`815aa97`](https://github.com/platzhersh/oehrpy/commit/815aa971e7d7e065d6e849d303273b1931c869ab))

- **website**: Load oehrpy wheel in validator without micropip (#78)
  ([#78](https://github.com/platzhersh/oehrpy/pull/78),
  [`86e5d7c`](https://github.com/platzhersh/oehrpy/commit/86e5d7cb76efeb9c540fbeb4a92724ef28409448))

- **website**: Menu button header nav on small screens (#83)
  ([#83](https://github.com/platzhersh/oehrpy/pull/83),
  [`f3ed997`](https://github.com/platzhersh/oehrpy/commit/f3ed997bb4329ea3ab039f8f9b60556beee15f3c))

- **website**: Square favicon and brand kit header/footer (#81)
  ([#81](https://github.com/platzhersh/oehrpy/pull/81),
  [`1cb1e1a`](https://github.com/platzhersh/oehrpy/commit/1cb1e1a6854f0f096448aff6d5fd7105b473ada4))

### Build System

- **deps**: Bump picomatch from 2.3.1 to 2.3.2 in /vscode-extension (#46)
  ([#46](https://github.com/platzhersh/oehrpy/pull/46),
  [`9e5adaf`](https://github.com/platzhersh/oehrpy/commit/9e5adaf0bf1f916f73e00e3435096cf4f7ef7703))

- **deps-dev**: Bump brace-expansion from 1.1.12 to 1.1.21 in /vscode-extension (#91)
  ([#91](https://github.com/platzhersh/oehrpy/pull/91),
  [`ca3ffba`](https://github.com/platzhersh/oehrpy/commit/ca3ffba76fa45a33a427b793a19900bad54101cf))

- **deps-dev**: Bump flatted from 3.4.1 to 3.4.2 in /vscode-extension (#47)
  ([#47](https://github.com/platzhersh/oehrpy/pull/47),
  [`931ff22`](https://github.com/platzhersh/oehrpy/commit/931ff221a1f89c1e9a47f10215505566749cd193))

- **deps-dev**: Bump form-data from 4.0.5 to 4.0.6 in /vscode-extension (#64)
  ([#64](https://github.com/platzhersh/oehrpy/pull/64),
  [`320a2fb`](https://github.com/platzhersh/oehrpy/commit/320a2fbf30d2f63364d67c10c400574eb2ee79f9))

- **deps-dev**: Bump markdown-it from 14.2.0 to 14.3.2 in /vscode-extension (#92)
  ([#92](https://github.com/platzhersh/oehrpy/pull/92),
  [`3f350eb`](https://github.com/platzhersh/oehrpy/commit/3f350eb5ae39c411aa31ef528b48db45efccbca1))

- **deps-dev**: Bump tmp from 0.2.5 to 0.2.7 in /vscode-extension (#48)
  ([#48](https://github.com/platzhersh/oehrpy/pull/48),
  [`bdd2912`](https://github.com/platzhersh/oehrpy/commit/bdd291220efa783833ca2b4dd1158ab8e86c03e8))

- **deps-dev**: Bump undici from 7.23.0 to 7.30.0 in /vscode-extension (#90)
  ([#90](https://github.com/platzhersh/oehrpy/pull/90),
  [`9c6cc50`](https://github.com/platzhersh/oehrpy/commit/9c6cc5087d31f2cb0028f6837d077768b0079eeb))

### Continuous Integration

- **release**: Cut releases on demand instead of on every push (#80)
  ([#80](https://github.com/platzhersh/oehrpy/pull/80),
  [`b3176cd`](https://github.com/platzhersh/oehrpy/commit/b3176cd95a3d340f0f0995c1e0421fa6d80c2ef4))

### Documentation

- Add end-to-end FLAT example (RM values to FLAT to CDR) (#88)
  ([#88](https://github.com/platzhersh/oehrpy/pull/88),
  [`7dc4062`](https://github.com/platzhersh/oehrpy/commit/7dc4062b82962397dcddd036fc0ca24560c29cc4))

- Add per-CDR feature support matrix (#89) ([#89](https://github.com/platzhersh/oehrpy/pull/89),
  [`f33f3bf`](https://github.com/platzhersh/oehrpy/commit/f33f3bf4cb2538c2689e2635665c67708815e20d))

### Features

- **client**: Add ferroehr support via generic its-rest client (#86)
  ([#86](https://github.com/platzhersh/oehrpy/pull/86),
  [`080d0e9`](https://github.com/platzhersh/oehrpy/commit/080d0e9f08e5bc0ff0d39342ff6b19cf2347cb7e))

- **client**: Add get_template_example with detail_level and type (#84)
  ([#84](https://github.com/platzhersh/oehrpy/pull/84),
  [`a45ad03`](https://github.com/platzhersh/oehrpy/commit/a45ad03e7615bf56d7d549ef8e0405651e6270e4))

- **website**: Add hero badges and footer copyright note (#85)
  ([#85](https://github.com/platzhersh/oehrpy/pull/85),
  [`5008619`](https://github.com/platzhersh/oehrpy/commit/5008619d4a85e3f1ef310885087abe3ae3efe6be))

- **website**: Seo improvements for oehrpy.dev (#82)
  ([#82](https://github.com/platzhersh/oehrpy/pull/82),
  [`9b5bf47`](https://github.com/platzhersh/oehrpy/commit/9b5bf4725ced35dca53f2ce7f38586ee5999f4b4))


## v0.16.1 (2026-09-24)

### Bug Fixes

- **website**: Serve from oehrpy.dev root and retire old docs site (#79)
  ([#79](https://github.com/platzhersh/oehrpy/pull/79),
  [`d383fb7`](https://github.com/platzhersh/oehrpy/commit/d383fb7554948513f187a4d403ca992b61c5f9f3))

### Continuous Integration

- Bump github actions off deprecated node 20 runtime (#77)
  ([#77](https://github.com/platzhersh/oehrpy/pull/77),
  [`2672ef8`](https://github.com/platzhersh/oehrpy/commit/2672ef852ebb693ee85ac91531c3820e0ea0b9f4))


## v0.16.0 (2026-09-24)

### Build System

- **deps**: Bump markdown-it and @vscode/vsce in /vscode-extension (#62)
  ([#62](https://github.com/platzhersh/oehrpy/pull/62),
  [`491ca0b`](https://github.com/platzhersh/oehrpy/commit/491ca0b58737f7242da6f3eb0450b6de64914068))

- **deps-dev**: Bump qs from 6.15.0 to 6.15.2 in /vscode-extension (#50)
  ([#50](https://github.com/platzhersh/oehrpy/pull/50),
  [`780f54f`](https://github.com/platzhersh/oehrpy/commit/780f54f0961fc8eb47c4de723e93086d0795eacf))

### Documentation

- Add star history, downloads badge, related project links (#75)
  ([#75](https://github.com/platzhersh/oehrpy/pull/75),
  [`93a6866`](https://github.com/platzhersh/oehrpy/commit/93a68660d54a19f43e7f2eeef13c960f2cd1fc6b))

### Features

- **website**: Migrate github pages site to astro (#76)
  ([#76](https://github.com/platzhersh/oehrpy/pull/76),
  [`6f25429`](https://github.com/platzhersh/oehrpy/commit/6f25429eeb1ed7f9f6c3228106ffbf545fd1db8d))


## v0.15.0 (2026-06-03)

### Features

- **vscode**: Add OPT template validation (Phase 3E) (#60)
  ([#60](https://github.com/platzhersh/oehrpy/pull/60),
  [`dc13532`](https://github.com/platzhersh/oehrpy/commit/dc13532f6398ec76c15fdbe7fe00b1de45214780))


## v0.14.1 (2026-06-01)

### Bug Fixes

- **vscode**: Validate in-process + add oehrpy.validation CLI (#59)
  ([#59](https://github.com/platzhersh/oehrpy/pull/59),
  [`4491765`](https://github.com/platzhersh/oehrpy/commit/4491765072153e898e32fbf777f3bbccb5a4a9d4))

### Testing

- **vscode**: Expand Web Template tree parsing unit tests (#58)
  ([#58](https://github.com/platzhersh/oehrpy/pull/58),
  [`ea00256`](https://github.com/platzhersh/oehrpy/commit/ea00256a812599cee83e11e8c1279926a36a032a))


## v0.14.0 (2026-06-01)

### Build System

- **deps**: Pin dependencies to exact versions and drop unused extras (#53)
  ([#53](https://github.com/platzhersh/oehrpy/pull/53),
  [`0c941ee`](https://github.com/platzhersh/oehrpy/commit/0c941eefbbe369120994a2520f8df1b2c94b8aef))

### Features

- **vscode**: Add Web Template tree view to Explorer sidebar (#55)
  ([#55](https://github.com/platzhersh/oehrpy/pull/55),
  [`aef2e1e`](https://github.com/platzhersh/oehrpy/commit/aef2e1e1b3c2cf87c536a7a414b17215758af4ac))


## v0.13.0 (2026-05-31)

### Features

- **vscode**: Add FLAT path autocomplete from Web Template (#52)
  ([#52](https://github.com/platzhersh/oehrpy/pull/52),
  [`10b2ee7`](https://github.com/platzhersh/oehrpy/commit/10b2ee7a2d2e2415bcf8150866bddbe9074f9e03))


## v0.12.0 (2026-05-31)

### Features

- Add VS Code extension for FLAT format validation (#25)
  ([#25](https://github.com/platzhersh/oehrpy/pull/25),
  [`c71deb9`](https://github.com/platzhersh/oehrpy/commit/c71deb9c82f4c7378a38dea64ab982bf24377d2d))


## v0.11.0 (2026-05-31)

### Features

- **docs**: Improve GitHub Pages SEO (#44) ([#44](https://github.com/platzhersh/oehrpy/pull/44),
  [`e8b8aec`](https://github.com/platzhersh/oehrpy/commit/e8b8aec0493949abdc78dfd543102d7753076d86))


## v0.10.0 (2026-05-31)

### Features

- **client**: Add contribution support (PRD-0003) (#43)
  ([#43](https://github.com/platzhersh/oehrpy/pull/43),
  [`15be69b`](https://github.com/platzhersh/oehrpy/commit/15be69bfa7a7da8d72a4acb3b7bf0042e3dbc922))


## v0.9.0 (2026-04-11)

### Features

- Rename package from openehr_sdk to oehrpy (#40)
  ([#40](https://github.com/platzhersh/oehrpy/pull/40),
  [`6b9b835`](https://github.com/platzhersh/oehrpy/commit/6b9b835e2a679d4497342e65f3827235cc0446e5))


## v0.8.1 (2026-04-11)

### Bug Fixes

- Add fallback to admin API for EHRBase 2.x template deletion (#39)
  ([#39](https://github.com/platzhersh/oehrpy/pull/39),
  [`88a985e`](https://github.com/platzhersh/oehrpy/commit/88a985e68bbda001bac595349465e13e37a4ac99))


## v0.8.0 (2026-04-10)

### Features

- Add template management methods (PRD-0013)
  ([`03c11e8`](https://github.com/platzhersh/oehrpy/commit/03c11e8c878907970ccb12c1915bfe51d6cbd210))


## v0.7.0 (2026-04-04)

### Documentation

- Add openEHR workflow diagram page and PRD-0012 (#36)
  ([#36](https://github.com/platzhersh/oehrpy/pull/36),
  [`3b36429`](https://github.com/platzhersh/oehrpy/commit/3b36429cc754869785d9c19369a880962095edff))

### Features

- Add ADR-0005 Web Template as primary source for FLAT paths (#37)
  ([#37](https://github.com/platzhersh/oehrpy/pull/37),
  [`6ffa144`](https://github.com/platzhersh/oehrpy/commit/6ffa144847a07e762d121a7454af1dbd668ceca1))


## v0.6.2 (2026-04-04)

### Bug Fixes

- **validation**: Accept ctx/ shorthand paths in FlatValidator (#35)
  ([#35](https://github.com/platzhersh/oehrpy/pull/35),
  [`9cac026`](https://github.com/platzhersh/oehrpy/commit/9cac0261679280fa569108423773bd84ed91ee23))


## v0.6.1 (2026-03-17)

### Bug Fixes

- Refactor dropdown click handling to use document-level event delegation (#32)
  ([#32](https://github.com/platzhersh/oehrpy/pull/32),
  [`c1b8f1f`](https://github.com/platzhersh/oehrpy/commit/c1b8f1fc7a58ae7d59897465b40dcce86ee47a3d))


## v0.6.0 (2026-03-13)

### Code Style

- Refactor layout from CSS Grid to Flexbox with improved responsiveness (#30)
  ([#30](https://github.com/platzhersh/oehrpy/pull/30),
  [`f1007c9`](https://github.com/platzhersh/oehrpy/commit/f1007c9b20615b08ec5771faf4e4b167daecc495))

### Features

- Add web GUI tools: converter, explorer, and migration helper (#31)
  ([#31](https://github.com/platzhersh/oehrpy/pull/31),
  [`d169919`](https://github.com/platzhersh/oehrpy/commit/d169919d797168b437a5c1049b4f28de4ddfc3ef))


## v0.5.0 (2026-03-12)

### Code Style

- Align validator page styling with docs site branding (#27)
  ([#27](https://github.com/platzhersh/oehrpy/pull/27),
  [`f00f051`](https://github.com/platzhersh/oehrpy/commit/f00f0515352f05521bc964a9b809952a014cb3f9))

### Features

- Add OPT validator with XML, semantic, structural, and FLAT path checks (#29)
  ([#29](https://github.com/platzhersh/oehrpy/pull/29),
  [`e853d39`](https://github.com/platzhersh/oehrpy/commit/e853d39a75730b36abb95b312173865dab34ae8b))


## v0.4.0 (2026-03-12)

### Features

- Add Pyodide integration for Python-backed FLAT validator (#26)
  ([#26](https://github.com/platzhersh/oehrpy/pull/26),
  [`5637e2f`](https://github.com/platzhersh/oehrpy/commit/5637e2fa6c3ad645798915af615122b5655b08e7))


## v0.3.0 (2026-03-12)

### Features

- Add FLAT format validator with web UI and Python API (#24)
  ([#24](https://github.com/platzhersh/oehrpy/pull/24),
  [`6e18d76`](https://github.com/platzhersh/oehrpy/commit/6e18d7647c11f6c4cecd81a3c5b08017c9062d56))


## v0.2.1 (2026-02-04)

### Bug Fixes

- Support EHRBase 2.0 JSON format and improve composition retrieval (#21)
  ([#21](https://github.com/platzhersh/oehrpy/pull/21),
  [`9afd769`](https://github.com/platzhersh/oehrpy/commit/9afd769c073cc2dea5c084d279fd42a6c02fb691))


## v0.2.0 (2026-02-04)

### Documentation

- Add PRDs for composition lifecycle, audit, builders, and EHR management (#19)
  ([#19](https://github.com/platzhersh/oehrpy/pull/19),
  [`1542994`](https://github.com/platzhersh/oehrpy/commit/1542994dd9c5319b268041ab6f114d45377a3791))

### Features

- Add composition versioning and update operations (PRD-0002) (#20)
  ([#20](https://github.com/platzhersh/oehrpy/pull/20),
  [`eadb0c9`](https://github.com/platzhersh/oehrpy/commit/eadb0c9f7714aa4bbfb0e7fce3cbd8e6481a7ce9))


## v0.1.1 (2026-01-31)

### Bug Fixes

- Resolve integration test failures against EHRBase 2.0 (#18)
  ([#18](https://github.com/platzhersh/oehrpy/pull/18),
  [`ca63003`](https://github.com/platzhersh/oehrpy/commit/ca6300326200e5a497f895c6a6f0ce67d4fecffc))


## v0.1.0 (2026-01-31)

### Bug Fixes

- Install build module inside semantic-release Docker container (#17)
  ([#17](https://github.com/platzhersh/oehrpy/pull/17),
  [`23ced62`](https://github.com/platzhersh/oehrpy/commit/23ced6206b6f18ad8e55576c3201b0afdb60685a))

- Update FLAT format paths based on EHRBase 2.26.0 web template (#11)
  ([#11](https://github.com/platzhersh/oehrpy/pull/11),
  [`1a4d0aa`](https://github.com/platzhersh/oehrpy/commit/1a4d0aaca0640711ceef771e00ba5e16560ee523))

### Documentation

- Add contribution guidelines (#14) ([#14](https://github.com/platzhersh/oehrpy/pull/14),
  [`8b12373`](https://github.com/platzhersh/oehrpy/commit/8b123738235b96e226e356ff9a0484a056f639c8))

- Add OPT Parser documentation to GitHub Pages (#9)
  ([#9](https://github.com/platzhersh/oehrpy/pull/9),
  [`7ed27de`](https://github.com/platzhersh/oehrpy/commit/7ed27de53baaddc53c50e23cc4d4613495f339bf))

### Features

- Add automated release workflow with python-semantic-release (#16)
  ([#16](https://github.com/platzhersh/oehrpy/pull/16),
  [`8201f6a`](https://github.com/platzhersh/oehrpy/commit/8201f6aadc9b7e008bcaf5d4a12c0880222852e1))

- Add complete OPT (Operational Template) support with builder generation (#8)
  ([#8](https://github.com/platzhersh/oehrpy/pull/8),
  [`f938e23`](https://github.com/platzhersh/oehrpy/commit/f938e23293db86c613b041e8301403367325b82c))

- Add GitHub Actions CI/CD workflow (#3) ([#3](https://github.com/platzhersh/oehrpy/pull/3),
  [`ad43fdd`](https://github.com/platzhersh/oehrpy/commit/ad43fdd104dea399efdc013f718ee94f9df01ad5))

- Add PyPI publishing support (#13) ([#13](https://github.com/platzhersh/oehrpy/pull/13),
  [`052e447`](https://github.com/platzhersh/oehrpy/commit/052e44759657f036114e7eab8a652b0cb0883aae))

- Implement features from PRD-0000 (#2) ([#2](https://github.com/platzhersh/oehrpy/pull/2),
  [`829ea0b`](https://github.com/platzhersh/oehrpy/commit/829ea0bde75e20d1b72c4c2409c0ed0cb3084cfa))

- Set up GitHub Pages with landing page and brand kit (#4)
  ([#4](https://github.com/platzhersh/oehrpy/pull/4),
  [`aa65777`](https://github.com/platzhersh/oehrpy/commit/aa657770be4a2da13898c83b3bc21abe475f3ac3))

### Testing

- Add integration test setup with ehrbase (#10)
  ([#10](https://github.com/platzhersh/oehrpy/pull/10),
  [`f1a2aa0`](https://github.com/platzhersh/oehrpy/commit/f1a2aa00669cf46b265a8209c9a012436de9a980))
