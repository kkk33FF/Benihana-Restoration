from local import lines, params

annreport = []


def anniversary(i, q, first, last, start_at, stop_at, title):
    a = es(q)
    h = params(i)
    if start_at == "rp":
        start_at = stop_at = next(j for j, e in enumerate(a) if e["Name"] == "rp_flag_set")
    assert not any(
        e["Name"]
        in ("spflag_set", "adv_flag_change", "rp_flag_set", "choices", "game_end", "file_change")
        for e in walk(a[start_at:stop_at])
    )

    def clip(lo, hi):
        ops = []
        for j in range(lo, hi + 1):
            speaker, t = lines[i][j - 1]
            t = clean(t)
            if not t:
                continue
            row = h[j - 1]
            for v in row:
                if "bgm/" + v.lower() in addresses:
                    ops.extend([cmd("bgm_play", addresses["bgm/" + v.lower()], 300), batch])
            screens = [
                (k, row[u + 1].lower()) for u, k in enumerate(row[:-1]) if k in ("MAC.EV", "MAC.BG")
            ]
            for kind, v in screens:
                if kind == "MAC.EV":
                    assert "adveventimage/pc22_ann5_" + v in addresses, v
                    ops.extend([cmd("change_background_ev", "pc22_ann5_" + v, 250), batch])
                elif "advbackground/" + v in addresses:
                    ops.extend(
                        [cmd("change_background", addresses["advbackground/" + v], 250), batch]
                    )
            for v in row:
                if "voice/pc22_ann5_" + v.lower() in addresses:
                    ops.append(cmd("voice_play", "pc22_ann5_" + v.lower()))
            if speaker in names:
                ops.append(cmd("speaker_change", names[speaker]))
            elif speaker:
                t = speaker + t
            if speaker in names and not t.startswith(("（", "「", "『")):
                t = "「" + t + "」"
            ops.extend([cmd("maintxt_print", add(f"$KA_ANN5_{i}_{j:04}", t, t)), batch])
        return ops

    if i == 174:
        inner = labels("ANN5_N", *[(t, t) for _, t in lines[i][38:40]])
        body = (
            clip(1, 17)
            + clip(19, 38)
            + prompt(inner)
            + [when(0, clip(41, 50)), when(1, clip(51, 51))]
            + clip(52, 220)
        )
    else:
        body = clip(first, last)
    entry = labels(
        "ANN5_" + str(i),
        ("Steam版のまま進む", "继续 Steam 原剧情"),
        (
            ("後日談２" if 138 <= i <= 144 else "五周年追加") + "（18+）",
            ("五周年后日谈２" if 138 <= i <= 144 else "五周年追加") + "（日文 18+）",
        ),
    )
    extra = [reset] + body
    if i == 204:
        extra = [cmd("bgm_play", "ayashi", 300), batch] + extra
    if gallery:
        parents = {
            174: "RP_noru_shitto2",
            175: "RP_noru_shitto2",
            204: "RP_ruzi_bad",
            136: "RP_esuta_2",
            137: "RP_esuta_best9",
        }
        parent = parents[i] if i in parents else parent_label([q])
        suffix = {174: "·1", 175: "·2"}.get(i, "")
        extra.append(gallery.add(parent, f"ann{i}", extra, restore(a[:start_at]), suffix))
    if i in (174, 175):
        extra += clear
    if start_at == stop_at:
        node = prompt(entry) + [when(1, extra + clear)]
    else:
        replay = labels(
            "ANN5_R" + str(i),
            ("Steam版の場面を読む", "阅读对应的 Steam 剧情"),
            ("そのまま先へ", "直接继续后续剧情"),
        )
        back = restore(a[:start_at])
        if i == 175:
            back = [
                cmd("change_background", "nole_yu", 300),
                batch,
                cmd("bgm_play", "ayashi", 0),
                batch,
            ]
        node = prompt(entry) + [
            when(1, extra + prompt(replay) + [when(0, back or [reset])]),
            when(0, a[start_at:stop_at]),
        ]
    ops = a[:start_at] + node + a[stop_at:]
    emit(q, ops)
    annreport.append(
        dict(
            i=i,
            q=q,
            title=title,
            lo=start_at,
            hi=stop_at,
            text=len(textkeys(body)),
            voices=sum(e["Name"] == "voice_play" for e in walk(body)),
            cg=sorted(
                set(e["Contents"][0] for e in walk(body) if e["Name"] == "change_background_ev")
            ),
        )
    )


for event_id, script_id in [
    (138, "name_e_gojitudan_1c"),
    (139, "name_naran_gojitudan_5c"),
    (140, "noru_gojitudan"),
    (141, "ruzi_gojitudan"),
    (142, "sefu_gojitudan"),
    (143, "name_suren_gojitudan_3c"),
    (144, "name_toya_gojitudan_6c"),
]:
    anniversary(event_id, script_id, 1, len(lines[event_id]), "rp", None, "五周年追加")
anniversary(136, "name_e2_3c", 2, 849, "rp", None, "五周年追加")
anniversary(137, "name_ek9_2c", 1, 283, 495, 495, "五周年追加")
anniversary(174, "noru_shitto2", 1, 220, 3, 290, "五周年追加")
anniversary(175, "noru_shitto2_sel1_a", 2, 55, 1, 338, "五周年追加")
assert es("name_r11_2c")[239]["Contents"] == ["$KA_RUZI11_0404"]
anniversary(204, "name_r11_2c", 36, 381, 241, 255, "五周年追加")
assert len(annreport) == 12
print(f"五周年剧情  {len(annreport)} 个片段")
(base / "ann5_report.json").write_text(json.dumps(annreport, ensure_ascii=False, indent=1), "utf8")
