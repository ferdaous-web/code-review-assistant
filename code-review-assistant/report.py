"""Fusion, déduplication, tri et affichage des remarques."""
ORDER = {"critique": 0, "important": 1, "mineur": 2}
ICONS = {"critique": "🔴", "important": "🟠", "mineur": "🟡"}


def merge(issues: list[dict]) -> list[dict]:
    """Déduplique (même fichier, même ligne, même catégorie) puis trie."""
    seen, merged = {}, []
    for issue in issues:
        key = (issue["file"], issue["line"], issue.get("category"))
        if key in seen:
            seen[key]["source"] += f"+{issue['source']}"  # confirmé par 2 sources
            continue
        seen[key] = issue
        merged.append(issue)
    return sorted(merged, key=lambda i: (ORDER.get(i["severity"], 3),
                                         i["file"], i["line"]))


def print_report(issues: list[dict]) -> None:
    if not issues:
        print("✅ Aucun problème détecté.")
        return
    print(f"\n=== {len(issues)} remarque(s) ===\n")
    for i in issues:
        icon = ICONS.get(i["severity"], "•")
        print(f"{icon} {i['file']}:{i['line']}  [{i['severity']}] "
              f"({i.get('category', '?')}, {i['source']})")
        print(f"   {i['message']}")
        if i.get("suggestion"):
            print(f"   💡 {i['suggestion']}")
        print()