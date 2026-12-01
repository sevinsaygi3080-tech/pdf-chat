"""UTF-8 bounded chunks for locally indexing long PDF paragraphs."""

def embedding_slices(text: str, limit: int = 480) -> list[str]:
    """Split without losing characters, even if a PDF has no sentence boundaries.

    The byte cap is conservative, not a claim about a particular tokenizer.
    Boundary whitespace is kept so joining the result reproduces the input.
    """
    if limit < 4:
        raise ValueError('UTF-8 slice limit too small')
    out=[]
    start=0
    while start < len(text):
        used=0; end=start; last_space=None; last_sentence=None
        while end < len(text):
            size=len(text[end].encode('utf-8'))
            if used + size > limit: break
            used += size
            end += 1
            if text[end-1].isspace() and used >= limit // 2:
                last_space=end
                # Tables and sentences have stronger boundaries than arbitrary words.
                if text[end-1] == "\n" or (end >= 2 and text[end-2] in ".!?。"):
                    last_sentence=end
        if end < len(text) and last_sentence is not None:
            end=last_sentence
        elif end < len(text) and last_space is not None:
            end=last_space
        out.append(text[start:end])
        start=end
    return out


def split_document_with_metadata(pdf_text: str, base_limit: int = 360,
                                 total_limit: int = 480) -> tuple[list[str], list[int], list[dict]]:
    """Split once; metadata tracks only recognisable Markdown headings/tables.

    Heading locations are physical page numbers. Table headers are attached
    only to chunks from the same detected table block; continuation across page
    boundaries is deliberately not guessed.
    """
    import re
    if not pdf_text.strip():
        return [], [], []
    if "\f" in pdf_text:
        pages = [re.sub(r"^\s*--- Sayfa \d+ ---\s*", "", p).strip()
                 for p in pdf_text.split("\f")]
    elif re.search(r"--- Sayfa \d+ ---", pdf_text):
        pages = re.split(r"--- Sayfa \d+ ---", pdf_text)
        if re.match(r"^\s*--- Sayfa \d+ ---", pdf_text):
            pages = pages[1:]
        pages = [p.strip() for p in pages]
    else:
        pages = [pdf_text.strip()]

    def heading(part):
        first = part.split("\n", 1)[0].strip()
        match = re.match(r"^(#{1,6})[ \t]+(.+?)\s*#*\s*$", first)
        return (len(match.group(1)), match.group(2).strip()) if match else None

    def table_header(part):
        lines = part.splitlines()
        if len(lines) < 2 or "|" not in lines[0] or "|" not in lines[1]:
            return ""
        cells = [c.strip() for c in lines[1].strip().strip("|").split("|")]
        if len(cells) < 2 or not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            return ""
        header = "\n".join(lines[:2]).strip()
        # Avoid presenting a truncated header as complete.
        return header if len(header) <= 800 else ""

    chunks=[]; page_map=[]; metadata=[]
    headings: list[tuple[int, int, str]] = []
    for page_idx, page in enumerate(pages):
        if not page:
            chunks.append("[boş sayfa]"); page_map.append(page_idx)
            metadata.append({"headings": tuple(headings), "table_header": ""})
            continue
        raw = re.split(r"\n\s*\n|\n(?=\s{2,})", page)
        blocks=[]
        # A heading and paragraph need not be separated by a blank line.
        for block in raw:
            for part in re.split(r"(?m)(?=^#{1,6}[ \t]+\S)", block):
                part = part.strip()
                if not part:
                    continue
                if heading(part) and "\n" in part:
                    first, remainder = part.split("\n", 1)
                    blocks.append(first.strip())
                    if remainder.strip(): blocks.append(remainder.strip())
                else:
                    blocks.append(part)
        paras=[]; current=""
        for para in blocks:
            if current and len(current)<30 and not (heading(current) or table_header(current) or heading(para) or table_header(para)):
                current += " " + para
            else:
                if current: paras.append(current)
                current=para
        if current: paras.append(current)
        pieces=[]; piece_meta=[]
        for para in paras:
            h = heading(para)
            if h:
                level, name = h
                headings = [entry for entry in headings if entry[0] < level]
                # A very long heading is ignored rather than falsely presented.
                if len(name) <= 200:
                    headings.append((level, page_idx + 1, name))
            table = table_header(para)
            candidate = bool(table and table.startswith("| [Tablo adayı; ilk satır başlık olarak yorumlandı] "))
            meta={"headings": () if candidate else tuple(headings), "table_header": table}
            if candidate:
                meta["table_candidate"] = True
                # Each generated chunk contains only complete source rows.  A
                # repeated header is metadata, not a fragmented search hit.
                rows=para.splitlines()[2:]
                groups=[]; group=[]; size=0
                for row in rows:
                    row_size=len(row.encode("utf-8"))
                    if row_size > base_limit:
                        groups=[]; group=[]; break
                    if group and size+1+row_size > base_limit:
                        groups.append("\n".join(group)); group=[]; size=0
                    size += row_size + (1 if group else 0)
                    group.append(row)
                if group: groups.append("\n".join(group))
                for part in groups:
                    pieces.append(part); piece_meta.append(meta.copy())
            else:
                for part in embedding_slices(para, base_limit):
                    pieces.append(part); piece_meta.append(meta.copy())
        for i, part in enumerate(pieces):
            chunk=part
            if i+1 < len(pieces) and not piece_meta[i+1].get("table_candidate"):
                marker="\n[...]"
                remaining=total_limit-len((part+marker).encode("utf-8"))
                if remaining >= 4:
                    chunk += marker + embedding_slices(pieces[i+1], remaining)[0]
            chunks.append(chunk); page_map.append(page_idx); metadata.append(piece_meta[i])
    return chunks, page_map, metadata


def split_document_chunks(pdf_text: str, base_limit: int = 360,
                          total_limit: int = 480) -> tuple[list[str], list[int]]:
    chunks, pages, _ = split_document_with_metadata(pdf_text, base_limit, total_limit)
    return chunks, pages


def metadata_search_text(meta: dict) -> str:
    """Supplemental search terms only; original chunk text stays unchanged."""
    headings = [str(h[2]) for h in meta.get("headings", ()) if len(h) == 3]
    table = meta.get("table_header", "")
    return "\n".join(headings + ([table] if table else []))


def split_token_bounded(text: str, tokenizer, max_tokens: int) -> list[str]:
    """Partition all characters into segments verified with an untruncated tokenizer."""
    if max_tokens < 4:
        raise ValueError('Token bütçesi çok küçük')
    if not text:
        return [text]
    def fits(value: str) -> bool:
        return len(tokenizer.encode(value).ids) <= max_tokens
    result=[]; start=0
    while start < len(text):
        rest=text[start:]
        if fits(rest):
            result.append(rest);break
        lo=1;hi=len(rest)-1;best=0
        while lo<=hi:
            mid=(lo+hi)//2
            if fits(rest[:mid]):
                best=mid;lo=mid+1
            else:
                hi=mid-1
        if best < 1:
            raise ValueError('Tek karakter token bütçesine sığmıyor')
        # Prefer a nearby word boundary without discarding its whitespace.
        boundary=max(rest.rfind(' ',0,best),rest.rfind('\n',0,best))
        if boundary >= best//2:
            best=boundary+1
        piece=rest[:best]
        # BPE length is not mathematically monotone: verify every emitted piece.
        while not fits(piece) and best>1:
            best-=1;piece=rest[:best]
        if not fits(piece):
            raise ValueError('Token bütçesi uygulanamadı')
        result.append(piece);start+=best
    return result
