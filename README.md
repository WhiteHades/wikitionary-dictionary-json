# Wiktionary Dictionary Dataset

Multi-language dictionary extracted from Wiktionary. 44 languages, 625MB total.

## Structure

```
dist/
├── English/
│   ├── a.json
│   ├── b.json
│   └── ... (26 files)
├── Spanish/
├── French/
└── ... (41 more)
```

## Languages

English, Latin, Spanish, Italian, Portuguese, German, French, Swedish, Finnish, Catalan, Polish, Dutch, Romanian, Mandarin, Norwegian (Bokmål), Norwegian (Nynorsk), Czech, Danish, Turkish, Japanese, Indonesian, Vietnamese, Lithuanian, Swahili, Slovak, Malay, Javanese, Sundanese, Chinese, Hausa, Norwegian, Arabic, Bengali, Bulgarian, Greek, Hebrew, Korean, Malayalam, Persian, Russian, Thai, Ukrainian

## Format

Each JSON file contains an array:

```json
[
  {
    "word": "hello",
    "pos": "interjection",
    "definition": "1. a greeting said when meeting someone. 2. a greeting used when answering the telephone."
  }
]
```

## Download

```bash
git lfs install
git clone https://github.com/WhiteHades/wikitionary-dictionary-json.git
```

## Usage

**Fetch specific language:**
```javascript
const res = await fetch('https://raw.githubusercontent.com/WhiteHades/wikitionary-dictionary-json/main/dist/English/a.json');
const entries = await res.json();
```

**Find word:**
```javascript
const word = 'hello';
const letter = word[0].toLowerCase();
const res = await fetch(`https://example.com/dist/English/${letter}.json`);
const entries = await res.json();
const match = entries.find(e => e.word === word);
```

**Store locally:**
```javascript
// IndexedDB, localStorage, etc.
const db = indexedDB.open('dictionary', 1);
// store entries array
```

## Credits

Source: Wiktextract by Yves Scherrer, Tatu Ylonen, Tatu Aarnio  
https://kaikki.org/

## License

CC-BY-SA 3.0 (Wiktionary derivative)
