import re
from pathlib import Path

def extract_footnotes_from_text(md_text):
    pattern = re.compile(r"\[\^\d+]:\s*([^\n:]+):\s*(.+)")
    matches = pattern.findall(md_text)

    word_def_map = {}
    for word, definition in matches:
        word = word.strip()
        definition = definition.strip()
        if word and word not in word_def_map:
            word_def_map[word] = definition
    return word_def_map

def convert_dict_to_blocks(word_def_map):
    blocks = []
    for word in sorted(word_def_map):
        definition = word_def_map[word]
        block = f"---\n# {word}\n\n{definition}"
        blocks.append(block)
    return "\n\n".join(blocks)

def load_existing_words(output_file):
    output_path = Path(output_file)
    if not output_path.exists():
        return set()

    existing_words = set()
    with output_path.open(encoding="utf-8") as f:
        for line in f:
            if line.startswith("# "):
                word = line[2:].strip()
                existing_words.add(word)
    return existing_words

def process_single_markdown_file(input_file, output_file):
    input_path = Path(input_file)
    output_path = Path(output_file)

    if not input_path.exists():
        print(f"❌ 找不到文件: {input_file}")
        return

    with input_path.open(encoding="utf-8") as f:
        content = f.read()

    word_defs = extract_footnotes_from_text(content)
    if not word_defs:
        print("⚠️ 当前文件中没有符合格式的脚注。")
        return

    existing_words = load_existing_words(output_path)
    new_word_defs = {
        word: definition
        for word, definition in word_defs.items()
        if word not in existing_words
    }

    if not new_word_defs:
        print("ℹ️ 所有词条都已存在，无需追加。")
        return

    converted_text = convert_dict_to_blocks(new_word_defs)

    with output_path.open("a", encoding="utf-8") as f:
        f.write("\n\n" + converted_text)

    print(f"✅ 已追加 {len(new_word_defs)} 个新词条到 {output_path}")

def main():
    input_path = input("请输入 Markdown 文件路径（支持拖入）: ").strip('"').strip()
    output_file = r"D:\\v\\ob\\NO.1\\definitions\\english.md"  # 固定输出路径
    process_single_markdown_file(input_path, output_file)

if __name__ == "__main__":
    main()
