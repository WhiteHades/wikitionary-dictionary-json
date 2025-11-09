#!/usr/bin/env python3
"""streaming multi-language wiktionary parser"""
import json, os, sys, time, psutil, re
from pathlib import Path
from multiprocessing import Pool
from collections import defaultdict

DATA_DIR = Path("dictionary-data")
INPUT_FILE = DATA_DIR / "raw-wiktextract-data.jsonl"
OUTPUT_ROOT = DATA_DIR / "dist"
TEMP_DIR = DATA_DIR / "temp-multi"
NUM_WORKERS = 8
MEMORY_LIMIT_MB = 2000
PROGRESS_EVERY_N = 10000

def sanitize_word(word):
    clean = ''.join(c for c in word.lower() if 'a' <= c <= 'z')
    return clean if clean and 'a' <= clean[0] <= 'z' else None

def clean_gloss(text):
    return re.sub(r'\([^)]*\)', '', text).strip()

def extract_definitions(senses):
    defs = []
    for i, sense in enumerate(senses[:5], 1):
        if 'glosses' in sense and sense['glosses']:
            cleaned = clean_gloss(sense['glosses'][0])
            if cleaned:
                defs.append(f"{i}. {cleaned}")
    return ' '.join(defs) if defs else None

def count_lines(filepath):
    print(f"[Phase 1] counting lines...")
    count = 0
    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            count += 1
            if count % 1000000 == 0:
                print(f"  {count:,} lines...")
    print(f"  total: {count:,}\n")
    return count

def process_chunk_streaming(args):
    filepath, start_line, end_line, worker_id, temp_dir = args
    process = psutil.Process(os.getpid())
    local_files = {}
    local_counts = defaultdict(int)
    total_processed = 0
    
    print(f"[Worker {worker_id}] lines {start_line:,} to {end_line:,}")
    
    with open(filepath, 'r', encoding='utf-8') as f:
        for current_line_num in range(end_line):
            line = f.readline()
            if not line:
                break
            if current_line_num < start_line:
                continue
            
            if total_processed > 0 and total_processed % 10000 == 0:
                mem_mb = process.memory_info().rss / 1024 / 1024
                if mem_mb > MEMORY_LIMIT_MB:
                    print(f"[Worker {worker_id}] ABORT: {mem_mb:.0f}MB")
                    break
                lang_summary = ', '.join(f"{lang}={count}" for lang, count in 
                                        sorted(local_counts.items(), key=lambda x: -x[1])[:5])
                print(f"[Worker {worker_id}] Line {current_line_num:,}: {lang_summary} ({mem_mb:.0f}MB)")
            
            try:
                data = json.loads(line)
                word = data.get('word', '')
                pos = data.get('pos', '')
                lang = data.get('lang', '')
                senses = data.get('senses', [])
                
                if not all([word, pos, lang, senses]):
                    total_processed += 1
                    continue
                
                clean_word = sanitize_word(word)
                if not clean_word:
                    total_processed += 1
                    continue
                
                definition = extract_definitions(senses)
                if not definition:
                    total_processed += 1
                    continue
                
                first_letter = clean_word[0]
                lang_dir = temp_dir / lang
                lang_dir.mkdir(exist_ok=True, parents=True)
                
                file_key = (lang, first_letter)
                if file_key not in local_files:
                    outpath = lang_dir / f"{first_letter}.jsonl"
                    local_files[file_key] = open(outpath, 'a', encoding='utf-8')
                
                entry = {'word': clean_word, 'pos': pos, 'definition': definition}
                local_files[file_key].write(json.dumps(entry, ensure_ascii=False) + '\n')
                local_files[file_key].flush()
                local_counts[lang] += 1
                total_processed += 1
                
            except (json.JSONDecodeError, KeyError, IndexError):
                total_processed += 1
                continue
    
    for f in local_files.values():
        f.close()
    
    print(f"[Worker {worker_id}] done: {total_processed:,} lines, {sum(local_counts.values()):,} entries")
    return dict(local_counts)

def merge_jsonl_to_json(temp_dir, output_dir):
    print("\n=== [Phase 3] merging ===\n")
    lang_dirs = [d for d in temp_dir.iterdir() if d.is_dir()]
    print(f"found {len(lang_dirs)} languages\n")
    
    for lang_dir in sorted(lang_dirs):
        lang = lang_dir.name
        lang_output = output_dir / lang
        lang_output.mkdir(exist_ok=True, parents=True)
        print(f"  {lang}...")
        
        for letter in 'abcdefghijklmnopqrstuvwxyz':
            jsonl_file = lang_dir / f"{letter}.jsonl"
            if not jsonl_file.exists():
                continue
            entries = []
            with open(jsonl_file, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        entries.append(json.loads(line))
                    except:
                        pass
            if entries:
                output_file = lang_output / f"{letter}.json"
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(entries, f, ensure_ascii=False, separators=(',', ':'))
                print(f"    {letter}.json: {len(entries)}")

def main():
    if not INPUT_FILE.exists():
        print("ERROR: raw-wiktextract-data.jsonl not found")
        return 1
    
    print(f"\n{'='*60}")
    print(f"multi-language wiktionary parser")
    print(f"workers: {NUM_WORKERS}  |  memory limit: {MEMORY_LIMIT_MB}MB/worker")
    print(f"{'='*60}\n")
    
    total_lines = count_lines(INPUT_FILE)
    chunk_size = total_lines // NUM_WORKERS
    chunks = []
    for i in range(NUM_WORKERS):
        start = i * chunk_size
        end = start + chunk_size if i < NUM_WORKERS - 1 else total_lines
        chunks.append((INPUT_FILE, start, end, i, TEMP_DIR))
    
    print(f"[Phase 2] {total_lines:,} lines across {NUM_WORKERS} workers")
    print(f"  chunk size: ~{chunk_size:,} lines\n")
    
    TEMP_DIR.mkdir(exist_ok=True, parents=True)
    start_time = time.time()
    
    with Pool(processes=NUM_WORKERS) as pool:
        results = pool.map(process_chunk_streaming, chunks)
    
    elapsed = time.time() - start_time
    print(f"\n[Phase 2] done in {elapsed/60:.1f} minutes")
    
    total_counts = defaultdict(int)
    for result in results:
        for lang, count in result.items():
            total_counts[lang] += count
    
    print(f"\ntop 20 languages:")
    for lang, count in sorted(total_counts.items(), key=lambda x: -x[1])[:20]:
        print(f"  {lang}: {count:,}")
    print(f"  ({len(total_counts)} total)\n")
    print(f"grand total: {sum(total_counts.values()):,} entries")
    
    merge_jsonl_to_json(TEMP_DIR, OUTPUT_ROOT)
    print(f"\n✓ complete in {(time.time() - start_time)/60:.1f} minutes")
    print(f"✓ output: {OUTPUT_ROOT}/\n")
    return 0

if __name__ == '__main__':
    sys.exit(main())
