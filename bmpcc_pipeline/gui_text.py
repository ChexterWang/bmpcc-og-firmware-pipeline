"""All user-visible text of the GUI, in English and Traditional Chinese.

This module is the single place to edit wording.  ``t(key)`` returns the text
in the current language (``set_lang``); texts with ``{placeholders}`` are
filled with ``t(key, name=...)``.  Patch descriptions, limits, parameter hints
and check messages live with the patches in ``patches.py``.
"""

LANG = "en"

LANG_NAMES = (("en", "English"), ("zh", "繁體中文"))

TEXT = {
    # --- window -----------------------------------------------------------
    "app_title": {
        "en": "BMPCC OG Firmware Patcher",
        "zh": "BMPCC OG 韌體 Patcher"},
    "subtitle": {
        "en": "Patch and flash BlamOS on the original Pocket Cinema Camera (PID bd73).",
        "zh": "為初代 Pocket Cinema Camera（PID bd73）修改並刷入 BlamOS。"},
    "disclaimer": {
        "en": "Experimental homebrew tool. Modified firmware can brick the camera. "
              "Use a spare body and keep the stock image + backups. Not affiliated "
              "with Blackmagic Design.",
        "zh": "實驗性的自製工具。修改過的韌體可能讓相機變磚。請使用備用機身，並保留原廠映像與備份。"
              "與 Blackmagic Design 無關。"},

    # --- section 1: stock image ----------------------------------------------
    "sec_stock": {
        "en": "1. Stock firmware (data-bd73.bin)",
        "zh": "1. 原廠韌體 (data-bd73.bin)"},
    "stock_hint": {
        "en": "Extract this from the official Blackmagic Camera Setup 2.8.1 installer. "
              "Do not redistribute it.",
        "zh": "請從官方 Blackmagic Camera Setup 2.8.1 安裝程式取出這個檔案，不要散佈它。"},
    "browse": {"en": "Browse…", "zh": "瀏覽…"},

    # --- section 2: patches -----------------------------------------------------
    "sec_patches": {"en": "2. Patches", "zh": "2. Patch 選擇"},
    "group_common": {"en": "Common", "zh": "常用"},
    "group_test": {"en": "Test and experimental", "zh": "測試與實驗"},
    "customize": {"en": "Customize", "zh": "自訂"},
    "is_default": {"en": "(default)", "zh": "（預設）"},
    "apply_order": {"en": "Will apply in this order:", "zh": "將依序套用："},
    "none_selected": {"en": "No patch selected.", "zh": "尚未勾選 patch。"},
    "cli_label": {"en": "Equivalent CLI:", "zh": "對應的 CLI："},
    # detail pane headings
    "h_limits": {"en": "Limitations", "zh": "限制"},
    "h_after": {"en": "After applying", "zh": "套用後要做的事"},
    "h_options": {"en": "Option", "zh": "選項"},
    "h_verified": {"en": "Verification", "zh": "實測狀況"},
    "h_writes": {"en": "What it changes", "zh": "改動範圍"},
    "h_credits": {"en": "Credits", "zh": "來源"},
    "opt_default": {"en": "Default", "zh": "預設值"},
    "opt_flag": {"en": "CLI flag", "zh": "CLI 旗標"},
    "opt_how": {
        "en": "Tick \"Customize\" under this patch in the list to change it; "
              "otherwise the default is used and the flag is left out of the CLI.",
        "zh": "在清單裡這個 patch 底下勾選「自訂」才能修改；沒勾就用預設值，CLI 也不帶這個旗標。"},
    # badges
    "cat_fix": {"en": "Fix", "zh": "修正"},
    "cat_preference": {"en": "Preference", "zh": "偏好"},
    "cat_compat": {"en": "Compat", "zh": "相容"},
    "cat_test": {"en": "Test", "zh": "測試"},
    "cat_experimental": {"en": "Experimental", "zh": "實驗"},
    "status_verified": {"en": "Hardware-verified", "zh": "已實機驗證"},
    "status_test": {"en": "Pipeline test", "zh": "流程測試用"},
    "status_experimental": {"en": "Known broken", "zh": "已知損壞"},
    "badge_experimental": {"en": "experimental", "zh": "experimental"},

    # --- section 3 and 4 ------------------------------------------------------------
    "sec_output": {"en": "3. Output image", "zh": "3. 輸出映像"},
    "save_as": {"en": "Save as…", "zh": "另存新檔…"},
    "sec_build": {"en": "4. Build and verify", "zh": "4. 建立與驗證"},
    "build": {"en": "Build patched image", "zh": "建立 patch 映像"},
    "verify": {"en": "Verify image", "zh": "驗證映像"},
    "fix_errors": {"en": "Fix the errors above first.", "zh": "請先修正上面的錯誤。"},
    "built_ok": {"en": "Built and verified", "zh": "已建立並驗證"},

    # --- section 5: flash (unchanged from the original GUI) ---------------------------
    "sec_flash": {
        "en": "5. Flash with the official updater",
        "zh": "5. 用官方更新程式刷入"},
    "camsetup_label": {"en": "CameraSetup.exe:", "zh": "CameraSetup.exe："},
    "detect": {"en": "Detect", "zh": "自動偵測"},
    "allow_same_version": {
        "en": "Allow re-flashing the same version (patches CameraSetup.exe, backup kept)",
        "zh": "允許重刷相同版本（會修改 CameraSetup.exe，並保留備份）"},
    "stage_launch": {"en": "Stage & launch updater", "zh": "放入並啟動更新程式"},
    "restore_stock": {"en": "Restore stock data-bd73.bin", "zh": "還原原廠 data-bd73.bin"},
    "restore_exe": {"en": "Restore CameraSetup.exe", "zh": "還原 CameraSetup.exe"},
    "sec_log": {"en": "Log", "zh": "記錄"},

    # --- dialogs ------------------------------------------------------------------------
    # shown when an experimental patch is ticked; {names} is a comma-separated list
    "dlg_exp_title": {"en": "Experimental patch", "zh": "Experimental patch"},
    "dlg_exp_body": {
        "en": "{names} is marked experimental. It was written for a specific use and "
              "has limits or less testing than the others; read its Limitations and "
              "Verification on the right before building.\n\nKeep it selected?",
        "zh": "{names} 標示為 experimental。它是為特定用途寫的，限制較多或測試較少；"
              "建立之前請先看右邊的「限制」與「實測狀況」。\n\n要保留勾選嗎？"},
    # shown before staging when a selected patch needs a clock re-sync after flashing
    "dlg_resync_title": {"en": "Re-sync the camera clock after flashing",
                         "zh": "刷完後要重新同步相機時間"},
    "dlg_resync_body": {
        "en": "{names} changes how the camera counts years, so the time already stored "
              "in the camera will read wrongly until it is set again.\n\n"
              "After the update finishes:\n"
              "  1. Close this tool.\n"
              "  2. Open the ORIGINAL Camera Setup first (from Program Files).\n"
              "  3. Then plug in the camera and let it sync the time.\n\n"
              "The patched CameraSetup.exe made by this tool never syncs the time.\n\n"
              "Continue?",
        "zh": "{names} 會改變相機計算年份的方式，所以相機裡已存的時間在重新設定之前會讀錯。\n\n"
              "更新完成之後：\n"
              "  1. 關閉這個工具。\n"
              "  2. 先開啟「原版」Camera Setup（Program Files 裡那個）。\n"
              "  3. 再接上相機，讓它同步時間。\n\n"
              "這個工具產生的已修改 CameraSetup.exe 不會同步時間。\n\n"
              "要繼續嗎？"},
    "dlg_flash_title": {"en": "Flash modified firmware?", "zh": "要刷入修改過的韌體嗎？"},
    "dlg_flash_body": {
        "en": "This will:\n"
              "  • back up the current data-bd73.bin as data-bd73.stock.bin\n"
              "  • copy the patched image as data-bd73.bin\n"
              "  • optionally patch CameraSetup.exe so it will re-flash\n"
              "  • launch the official updater\n\n"
              "Use the spare camera. Continue?",
        "zh": "接下來會：\n"
              "  • 把目前的 data-bd73.bin 備份成 data-bd73.stock.bin\n"
              "  • 把 patch 映像複製成 data-bd73.bin\n"
              "  • 視勾選修改 CameraSetup.exe，讓它可以重刷\n"
              "  • 啟動官方更新程式\n\n"
              "請使用備用相機。要繼續嗎？"},
    "err_missing_stock_title": {"en": "Missing input", "zh": "缺少輸入"},
    "err_missing_stock": {
        "en": "Select the stock data-bd73.bin first.",
        "zh": "請先選擇原廠 data-bd73.bin。"},
}


def set_lang(code):
    global LANG
    if code not in dict(LANG_NAMES):
        raise ValueError(f"unsupported language {code!r}")
    LANG = code


def t(key, **fmt):
    """Text for ``key`` in the current language, with ``{placeholders}`` filled."""
    entry = TEXT[key]
    s = entry.get(LANG) or entry["en"]
    return s.format(**fmt) if fmt else s
