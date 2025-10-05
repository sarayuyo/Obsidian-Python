import os
import re
import json
import hashlib
import spacy
from spacy.tokens import DocBin

nlp = spacy.load("en_core_web_sm")

CACHE_DIR = "./anchor_cache"
DOCBIN_DIR = "./doc_cache"
os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(DOCBIN_DIR, exist_ok=True)

ANCHOR_PATTERN = re.compile(r"\^([a-z]+-\d{3})$")

def get_lemmas_from_words(words_input):
    words = [w.strip() for w in words_input.replace("，", ",").split(",") if w.strip()]
    doc = nlp(" ".join(words))
    return {token.lemma_.lower() for token in doc if token.is_alpha}

def highlight_lemmas_in_text(text, target_lemmas):
    doc = nlp(text)
    tokens = [f"*{token.text}*" if token.is_alpha and token.lemma_.lower() in target_lemmas else token.text
              for token in doc]
    return re.sub(r'\s+', ' ', ' '.join(tokens)).strip()

def md5_hash(text):
    return hashlib.md5(text.strip().encode("utf-8")).hexdigest()

def get_cache_path(file_base): return os.path.join(CACHE_DIR, file_base + ".cache.json")
def get_docbin_path(file_base): return os.path.join(DOCBIN_DIR, file_base + ".spacy")

def load_cache(file_base):
    try:
        with open(get_cache_path(file_base), "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return None

def save_cache(file_base, data):
    with open(get_cache_path(file_base), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def save_docbin(file_base, doc_list):
    db = DocBin(store_user_data=True)
    for doc in doc_list:
        db.add(doc)
    db.to_disk(get_docbin_path(file_base))

def load_docbin(file_base):
    path = get_docbin_path(file_base)
    if os.path.exists(path):
        db = DocBin().from_disk(path)
        return list(db.get_docs(nlp.vocab))
    return None

def process_paragraphs(file_path, target_lemmas):
    file_name = os.path.basename(file_path)
    file_base = os.path.splitext(file_name)[0]
    mtime = os.path.getmtime(file_path)

    cache = load_cache(file_base) or {
        "mtime": None,
        "anchors": [],
        "lemmas": [],
        "para_hashes": {}
    }
    cached_mtime = cache.get("mtime")
    cached_anchors = set(cache.get("anchors", []))
    cached_lemmas = set(cache.get("lemmas", []))
    cached_para_hashes = cache.get("para_hashes", {})

    new_lemmas_to_check = target_lemmas - cached_lemmas
    file_changed = mtime != cached_mtime

    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()
    paragraphs = content.split("\n\n")
    modified_paragraphs = []
    matched_contexts = []
    match_count = len(cached_anchors)

    doc_list = load_docbin(file_base) if not file_changed else None
    docbin_updated = False
    new_doc_list = []

    for idx, para in enumerate(paragraphs):
        para = para.strip()
        if not para or re.match(r'^\[\^\d+\]', para):
            modified_paragraphs.append(para)
            continue

        para_hash = md5_hash(para)
        cached_hash = cached_para_hashes.get(str(idx))
        matched_lemmas = set()
        doc = None

        if not file_changed and cached_hash == para_hash and not new_lemmas_to_check:
            modified_paragraphs.append(para)
            continue

        if doc_list and idx < len(doc_list):
            doc = doc_list[idx]
        else:
            doc = nlp(para)
            docbin_updated = True
        new_doc_list.append(doc)

        for token in doc:
            if token.is_alpha and token.lemma_.lower() in target_lemmas:
                matched_lemmas.add(token.lemma_.lower())

        existing_anchor = None
        match = ANCHOR_PATTERN.search(para)
        if match:
            existing_anchor = match.group(1)

        if matched_lemmas:
            if existing_anchor:
                anchor = existing_anchor
            else:
                match_count += 1
                anchor = f"{list(matched_lemmas)[0]}-{match_count:03d}"
                para += f" ^{anchor}"

            modified_paragraphs.append(para)
            highlighted = highlight_lemmas_in_text(para, matched_lemmas)
            context = f"#### 匹配段落：[[{file_base}#^{anchor}]]\n\n{highlighted}\n"
            matched_contexts.append(context)
            cached_anchors.add(anchor)
        else:
            modified_paragraphs.append(para)

        cached_para_hashes[str(idx)] = para_hash

    new_text = "\n\n".join(modified_paragraphs)
    if new_text.strip() != content.strip():
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(new_text)

    if docbin_updated:
        save_docbin(file_base, new_doc_list)

    # 🔁 合并旧缓存记录
    merged_lemmas = cached_lemmas.union(target_lemmas)
    merged_anchors = cached_anchors

    cache_update = {
        "mtime": mtime,
        "lemmas": list(merged_lemmas),
        "anchors": list(merged_anchors),
        "para_hashes": cached_para_hashes
    }
    save_cache(file_base, cache_update)
    return matched_contexts

def read_files_and_search(folder_path, search_words, print_results=True, write_output=True):
    if not os.path.isdir(folder_path):
        print(f"❌ 文件夹无效: {folder_path}")
        return

    target_lemmas = get_lemmas_from_words(search_words)
    if not target_lemmas:
        print("❌ 无有效目标词")
        return

    if print_results:
        print(f"🔍 搜索目标词：{search_words}")
        print(f"📘 词元集合：{target_lemmas}")

    all_matches = {}

    for file_name in os.listdir(folder_path):
        if file_name.lower().endswith(".md"):
            file_path = os.path.join(folder_path, file_name)
            contexts = process_paragraphs(file_path, target_lemmas)
            if contexts:
                all_matches[file_name] = contexts

    if write_output and all_matches:
        with open("D:\\v\\ob\\NO.2\\result.md", "w", encoding="utf-8") as md:
            md.write(f"# 匹配结果\n\n")
            md.write(f"**目标单词：** `{search_words}`  \n")
            md.write(f"**词元集合（lemma）：** `{', '.join(target_lemmas)}`\n\n")
            for file_name, contexts in all_matches.items():
                for ctx in contexts:
                    md.write(ctx + "\n\n")
        if print_results:
            print("\n✅ 匹配完成")
    elif print_results:
        print("\n❌ 没有找到匹配段落。")

if __name__ == "__main__":
    folder_path = 'D:\\v\\ob\\NO.2\\2 英语'
    search_words = input("🔤 输入目标单词（逗号分隔）: ").strip()
    read_files_and_search(folder_path, search_words)
