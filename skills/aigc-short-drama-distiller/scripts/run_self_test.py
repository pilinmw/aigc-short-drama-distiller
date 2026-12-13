#!/usr/bin/env python3
"""
aigc-short-drama-distiller 全链路严苛自测套件 (run_self_test.py)

覆盖 5 项强制测试（全中文清晰输出，任一失败即退出非零码）：
1. 原剧基线提取器双格式验证：确保能精准解析「纯ASR语音台词流」与「标准影视对白剧本」；
2. 实测翻版样片全量质检：验证 examples/ 下两部标准对白翻版剧本 100% PASS 5 项硬核门禁；
3. 反面拦截测试 A（反八字顺口溜门禁）：故意喂入一段无角色名或等长八字快板顺口溜，断言必须精确 FAIL 拦截；
4. 反面拦截测试 B（禁碰外壳词 + 不可拍心理虚词）：故意塞入“心里难过”、“先愣住然后冷笑最后转身”或原剧禁碰词，断言必须精确 FAIL 拦截；
5. 防复读机分镜校验：运行 compile_ai_production_pack.py，断言产出 15秒分镜的动作描述互不重复率 > 95%（0复读机）。
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
REPO_ROOT = SKILL_DIR.parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from analyze_source_drama import analyze_source_file  # noqa: E402
from compile_ai_production_pack import compile_production_pack  # noqa: E402
from verify_remake_script import verify_script  # noqa: E402


def assert_true(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def test_1_source_analyzer_dual_format() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        asr_p = tmp / "sample_asr.txt"
        asr_p.write_text(
            "顾总，合同已经送到门口了\n别理他，先让他等半个小时\n沈小姐在后台改绣线呢\n"
            "谁准她碰苏绣屏风的？\n顾总您误会了，她救了急啊\n",
            encoding="utf-8",
        )
        rep_asr = analyze_source_file(asr_p)
        assert_true(rep_asr["detected_format"] == "asr_transcript", f"ASR格式识别错误: {rep_asr['detected_format']}")
        assert_true(rep_asr["total_turns"] == 5, f"ASR回合数统计错误: {rep_asr['total_turns']}")

        std_p = tmp / "sample_std.txt"
        std_p.write_text(
            "【第1集：茶室暗交锋】\n（茶室·午后）\n"
            "林初见：（指尖捏紧竹针，垂眸不语）“这套针法只传女不传外人。”\n"
            "陆时宴：（摘下金丝眼镜，身体前倾挡住门框）“那我今日便破一次例。”\n"
            "（第1集终）\n",
            encoding="utf-8",
        )
        rep_std = analyze_source_file(std_p)
        assert_true(rep_std["detected_format"] == "standard_script", f"标准格式识别错误: {rep_std['detected_format']}")
        assert_true(rep_std["total_turns"] == 2, f"标准格式回合数错误: {rep_std['total_turns']}")
    print("[PASS] 1. 原剧基线提取器双格式识别正常（ASR台词流 + 标准对白剧本）")


def test_2_examples_remakes_pass() -> None:
    case1_dir = REPO_ROOT / "examples" / "case1_romcom_chemistry_remake"
    case2_dir = REPO_ROOT / "examples" / "case2_midlife_family_remake"
    for name, cdir, banned in [
        ("案例一（直爽男二×含蓄女一×高冷男一轻喜剧）", case1_dir, ["陆氏财阀", "沈柔柔", "霸总替身"]),
        ("案例二（中老年家长里短×手艺反击爽剧）", case2_dir, ["万贯彩礼集团", "张大翠"]),
    ]:
        script_p = cdir / "02_remake_script.txt"
        assert_true(script_p.exists(), f"缺少实测剧本文件: {script_p}")
        rep = verify_script(script_p, banned_terms=banned, min_ep_chars=110, max_ep_chars=240)
        assert_true(
            rep["status"] == "PASS",
            f"{name} 未通过质检门禁！Failures: {json.dumps(rep['failures'], ensure_ascii=False)}",
        )
        print(
            f"[PASS] 2. {name} 质检全过："
            f"{rep['metrics']['episode_count']} 集 / "
            f"{rep['metrics']['total_turns']} 回合 / "
            f"纯台词 {rep['metrics']['total_spoken_chars']} 字 / "
            f"均句长 {rep['metrics']['mean_sentence_chars']} 字"
        )


def test_3_reject_doggerel() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        # 构造伪装成标准格式的“八字顺口溜”快板剧本（连续12句全为8字短句）
        bad_std = tmp / "doggerel_disguised.txt"
        lines = [
            "【AI辅助创作声明】本剧本由AI辅助生成。",
            "【第1集：测试顺口溜】",
            "（老宅客厅·夜）",
        ]
        eight_char_lines = [
            "五十寿宴刚刚开席", "亲家母就嫌我寒酸", "儿子逼我交出房卡", "儿媳让我滚回厨房",
            "一口热汤都没喝上", "半生付出喂了白眼", "老娘今天彻底清醒", "再也不当免费保姆",
            "收回房子立下规矩", "收拾包袱直接出门", "转身走进霓虹夜色", "明天开始重活一回",
            "所有委屈一笔勾销", "绝对不再回头半步",
        ]
        for i, dl in enumerate(eight_char_lines):
            spk = "陈姨" if i % 2 == 0 else "儿子"
            lines.append(f"{spk}：（站在门边说话）“{dl}。”")
        lines.append("（第1集终）")
        bad_std.write_text("\n".join(lines), encoding="utf-8")

        rep = verify_script(bad_std, min_ep_chars=100, max_ep_chars=240)
        assert_true(rep["status"] == "FAIL", "反面测试失败：伪装八字顺口溜居然逃过了质检！")
        joined = " ".join(rep["failures"])
        assert_true("顺口溜" in joined, f"拦截原因未明确命中顺口溜门禁：{rep['failures']}")

        # 构造无角色名裸句顺口溜
        bad_naked = tmp / "doggerel_naked.txt"
        bad_naked.write_text(
            "【AI辅助创作声明】AI辅助生成\n【第1集：裸句】\n（客厅·夜）\n"
            + "\n".join(eight_char_lines)
            + "\n（第1集终）\n",
            encoding="utf-8",
        )
        rep2 = verify_script(bad_naked, min_ep_chars=10, max_ep_chars=500)
        assert_true(rep2["status"] == "FAIL", "无角色名裸句顺口溜未被拦截！")
    print("[PASS] 3. 反面拦截测试 A 通过：精准拦截无角色名裸句与连续八字顺口溜快板")


def test_4_reject_unshootable_and_banned() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        bad_p = tmp / "bad_actions_and_leak.txt"
        bad_p.write_text(
            "【AI辅助创作声明】本剧本由AI辅助生成。\n"
            "【第1集：禁忌拦截测试】\n"
            "（老宅门前·午后）\n"
            "沈月：（心里难过，暗自庆幸）“我今天算是彻底看清你们陆氏财阀这帮人的真面目了。”\n"
            "周放：（她先愣住，然后冷笑，最后转身走向门外）“话别说太满，这事还没完呢。”\n"
            "沈月：（把帆布包往肩上一甩，抬脚跨出门槛）“账目复印件我已经交到街道调解室了，你们自己算去吧。”\n"
            "（第1集终）\n",
            encoding="utf-8",
        )
        rep = verify_script(bad_p, banned_terms=["陆氏财阀"], min_ep_chars=80, max_ep_chars=240)
        assert_true(rep["status"] == "FAIL", "不可拍心理词/多动作/禁碰词未被拦截！")
        joined = " ".join(rep["failures"])
        assert_true("心里难过" in joined, f"未拦截不可拍心理词：{rep['failures']}")
        assert_true("先愣住" in joined, f"未拦截多动作叠写：{rep['failures']}")
        assert_true("陆氏财阀" in joined, f"未拦截原剧禁碰词：{rep['failures']}")
    print("[PASS] 4. 反面拦截测试 B 通过：精准拦截不可拍心理虚词、多动作连塞与原剧禁碰词")


def test_5_non_repeater_storyboard_pack() -> None:
    with tempfile.TemporaryDirectory() as td:
        for slug in ("case1_romcom_chemistry_remake", "case2_midlife_family_remake"):
            cdir = REPO_ROOT / "examples" / slug
            out_dir = Path(td) / slug
            res = compile_production_pack(
                cdir / "02_remake_script.txt",
                cdir / "03_assets_bible.json",
                out_dir,
            )
            assert_true(res["total_blocks"] >= 18, f"{slug} 分镜块过少: {res['total_blocks']}")
            assert_true(
                res["unique_motion_ratio"] >= 0.95,
                f"{slug} 存在复读机分镜提示词！不重复率仅 {res['unique_motion_ratio']}",
            )
            assert_true((out_dir / "segments_15s_feishu.csv").exists(), "缺少飞书 CSV 导出")
            assert_true((out_dir / "jianying_timeline_draft.json").exists(), "缺少剪映时间轴草稿")
            print(
                f"[PASS] 5. {slug} 分镜编译通过："
                f"{res['total_blocks']} 段×15s（精跑档 {res['high_precision_blocks']} 段 / 走量档 {res['batch_blocks']} 段），"
                f"真实动作运镜不重复率 {res['unique_motion_ratio']*100:.1f}%"
            )


def test_6_three_gate_studio_workflow() -> None:
    wb_dir = REPO_ROOT / "automation_workbench"
    sys.path.insert(0, str(wb_dir))
    import server as wb_srv  # noqa: E402

    # 1x1 valid transparent PNG base64
    sample_png_b64 = (
        "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
    )

    real_asr_path = Path(
        "/Users/yanglingxiao/.gemini/antigravity/brain/31e37485-167d-42b7-b5aa-5868005ff7cd/.user_uploaded/media_1796958335577_21e5d3be.txt"
    )
    src_text = real_asr_path.read_text(encoding="utf-8", errors="replace") if real_asr_path.exists() else wb_srv.SYNTHETIC_SAMPLE_SOURCE

    job = wb_srv.studio_gate1_create(
        {
            "source_filename": "真实上传原剧测试.txt",
            "source_text": src_text,
            "viral_highlights": "直爽男二喜欢含蓄女一、男一帅且吃醋、台词搞笑",
            "target_audience": "年轻都市甜爽与搞笑受众",
            "target_episodes": 12,
            "via_n8n": True,
        }
    )
    job_id = job["job_id"]
    jdir = wb_srv.JOBS_ROOT / job_id
    try:
        assert_true(job["source_metrics"]["total_spoken_chars"] > 100, "未正确测出上传原剧基线字数")
        assert_true(not job["gate1_approved"], "新建任务不应该跳过人工审核1")

        # 未过闸门1与闸门2直接编译必须报错拦截
        blocked_g1 = False
        try:
            wb_srv.studio_gate3_compile({"job_id": job_id})
        except wb_srv.GateBlockedError:
            blocked_g1 = True
        assert_true(blocked_g1, "未过人工卡点1却放行编译了！")

        # 过闸门1（人工确认剧本）
        job = wb_srv.studio_gate1_save_approve({"job_id": job_id, "approve": True})
        assert_true(job["gate1_approved"], "闸门1放行状态未保存")

        # 闸门2仅确认1张图时仍必须拦截防烧钱！
        first_char = job["assets_bible"]["characters"][0]["id"]
        job = wb_srv.studio_gate2_update_asset(
            {
                "job_id": job_id,
                "asset_type": "char",
                "asset_id": first_char,
                "action": "upload",
                "data_url": sample_png_b64,
            }
        )
        blocked_g2 = False
        try:
            wb_srv.studio_gate3_compile({"job_id": job_id})
        except wb_srv.GateBlockedError:
            blocked_g2 = True
        assert_true(blocked_g2, "定妆照未全部确认锁定却放行了！防烧钱硬锁失效")

        # 全部勾选锁定后再编译打包 .zip
        job = wb_srv.studio_gate2_update_asset({"job_id": job_id, "action": "approve_all", "approved": True})
        assert_true(job["asset_lock_progress"]["all_locked"], "全选锁定失败")

        final_job = wb_srv.studio_gate3_compile({"job_id": job_id})
        assert_true(final_job["gate3_compiled"], "闸门3编译未置位")
        zip_p = jdir / final_job["zip_filename"]
        assert_true(zip_p.exists(), f"未找到输出 ZIP: {zip_p}")

        with zipfile.ZipFile(zip_p, "r") as zf:
            names = zf.namelist()
            assert_true("01_合规翻版标准剧本与查重单/翻版标准剧本.txt" in names, "ZIP缺剧本")
            assert_true(
                "03_全剧15秒视频模型投喂表(Excel飞书直接打开).csv" in names,
                "ZIP缺15秒飞书CSV表",
            )
            png_files = [n for n in names if n.startswith("02_已人工锁定角色与场景定妆图/") and n.endswith(".png")]
            jpg_files = [n for n in names if n.startswith("02_已人工锁定角色与场景定妆图/") and n.endswith(".jpg")]
            assert_true(len(png_files) >= 1, f"ZIP未打包上传的真实PNG定妆图: {names}")
            assert_true(len(jpg_files) >= 6, f"ZIP未自动打包内置Nano Banana真实JPG定妆图: {names}")
            csv_text = zf.read("03_全剧15秒视频模型投喂表(Excel飞书直接打开).csv").decode("utf-8-sig")
            assert_true("本镜必传定妆垫图文件" in csv_text and ".png" in csv_text and ".jpg" in csv_text, "CSV表未包含真实JPG/PNG定妆垫图引用")

        print(
            f"[PASS] 6. 三闸门防烧钱工作台闭环验证通过："
            f"原剧测出 {job['source_metrics']['total_spoken_chars']} 字 + 未锁定定妆照成功拦截 + 全部锁定后产出完整 ZIP（含 {len(jpg_files)} 张Nano Banana真图与必传垫图CSV）"
        )

        # 验证可灵标准库 HS256 JWT 签发与签名正确性（支持 AK+SK、AK:SK 与中转单 Key）
        import base64
        import hashlib
        import hmac

        jwt_tok = wb_srv.make_kling_bearer_token("test_ak_123", "test_sk_secret")
        parts = jwt_tok.split(".")
        assert_true(len(parts) == 3, f"可灵 JWT 格式错误: {jwt_tok}")
        pad = lambda s: s + "=" * (-len(s) % 4)
        hdr = json.loads(base64.urlsafe_b64decode(pad(parts[0])).decode("utf-8"))
        pay = json.loads(base64.urlsafe_b64decode(pad(parts[1])).decode("utf-8"))
        assert_true(hdr["alg"] == "HS256" and pay["iss"] == "test_ak_123", f"JWT 内容异常: {hdr} {pay}")
        expected_sig = wb_srv._b64url(
            hmac.new(b"test_sk_secret", f"{parts[0]}.{parts[1]}".encode("ascii"), hashlib.sha256).digest()
        )
        assert_true(hmac.compare_digest(parts[2], expected_sig), "可灵 HS256 JWT 验签不通过！")
        assert_true(wb_srv.make_kling_bearer_token("test_ak_123:test_sk_secret").count(".") == 2, "AK:SK 拆分失败")
        assert_true(wb_srv.make_kling_bearer_token("sk-proxy-only") == "sk-proxy-only", "中转单 Key 透传失败")
        print("[PASS] 7. 可灵 Kling AI 原生 HS256 JWT 鉴权签发与双模式兼容校验通过")
    finally:
        if jdir.exists():
            shutil.rmtree(jdir, ignore_errors=True)


def main() -> None:
    test_1_source_analyzer_dual_format()
    test_2_examples_remakes_pass()
    test_3_reject_doggerel()
    test_4_reject_unshootable_and_banned()
    test_5_non_repeater_storyboard_pack()
    test_6_three_gate_studio_workflow()
    print("\n全部 6 项全链路严苛自测 PASS！")


if __name__ == "__main__":
    main()
