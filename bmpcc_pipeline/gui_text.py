"""All user-visible text of the GUI, in English and Traditional Chinese.

This module is the single place to edit wording.  ``t(key)`` returns the text
in the current language (``set_lang``); texts with ``{placeholders}`` are
filled with ``t(key, name=...)``.  Patch descriptions, limits, parameter hints
and check messages live with the patches in ``patches.py``.
"""

LANG = "en"

LANG_NAMES = (("en", "English"), ("zh", "繁體中文"))

# The two views of the Patches block.  The names are not translated, like the
# language names, so the link looks the same in both languages.
VIEW_NAMES = (("simple", "Simple"), ("detailed", "Detailed"))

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
              "Use a spare camera and keep the stock image and backups. Not affiliated "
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
    "none_selected": {
        "en": "No patch selected. To return the camera to the stock firmware, press "
              "\"Flash stock firmware\" in step 4.",
        "zh": "尚未勾選 patch。要讓相機回到原廠韌體，請按第 4 步的「刷回原廠韌體」。"},
    "cli_label": {"en": "Equivalent CLI:", "zh": "對應的 CLI："},
    # detail pane headings
    "h_limits": {"en": "Limitations", "zh": "限制"},
    "h_after": {"en": "After applying", "zh": "套用後要做的事"},
    "h_options": {"en": "Options", "zh": "選項"},
    "h_verified": {"en": "Verification", "zh": "實測狀況"},
    "h_notes": {"en": "Notes", "zh": "備註"},
    "h_writes": {"en": "What it changes", "zh": "改動範圍"},
    "h_credits": {"en": "Credits", "zh": "來源"},
    "opt_default": {"en": "Default", "zh": "預設值"},
    "opt_flag": {"en": "CLI flag", "zh": "CLI 旗標"},
    "opt_how": {
        "en": "Tick \"Customize\" under this patch in the list to change it; "
              "otherwise the default is used and the flag is left out of the CLI.",
        "zh": "在清單裡這個 patch 底下勾選「自訂」才能修改；沒勾就用預設值，CLI 也不帶這個旗標。"},
    # Simple view (the wording of each patch lives with the patch, in ``Patch.simple``)
    "simple_after": {"en": "After flashing", "zh": "刷入後要做"},
    "simple_good": {"en": "Good to know", "zh": "請留意"},
    "simple_setting": {"en": "Setting", "zh": "設定值"},
    "simple_setting_hint": {"en": "change it in Detailed", "zh": "要修改請切到 Detailed"},
    "simple_customized": {"en": "customized", "zh": "已自訂"},
    "simple_default": {"en": "default", "zh": "預設"},
    "simple_footer": {
        "en": "Simple view hides technical details. Switch to Detailed to see limitations "
              "and verification.",
        "zh": "Simple 檢視隱藏技術細節。要看限制與實測狀況，請切到 Detailed。"},
    "tag_resync": {"en": "Needs clock re-sync", "zh": "需重新同步時間"},
    # badges
    "cat_fix": {"en": "Fix", "zh": "修正"},
    "cat_preference": {"en": "Preference", "zh": "偏好"},
    "cat_compat": {"en": "Compatibility", "zh": "相容"},
    "cat_test": {"en": "Test", "zh": "測試"},
    "cat_experimental": {"en": "Experimental", "zh": "實驗"},
    "status_verified": {"en": "Hardware-verified", "zh": "已實機驗證"},
    "status_test": {"en": "Pipeline test", "zh": "流程測試用"},
    "status_experimental": {"en": "Known broken", "zh": "已知損壞"},
    "badge_experimental": {"en": "experimental", "zh": "experimental"},

    # --- section 3 and 4 ------------------------------------------------------------
    "sec_output": {"en": "3. Output and build", "zh": "3. 輸出與建立"},
    "save_as": {"en": "Save as…", "zh": "另存新檔…"},
    "build": {"en": "Build patched image", "zh": "建立 patch 映像"},
    "verify": {"en": "Verify image", "zh": "驗證映像"},
    "fix_errors": {"en": "Fix the errors above first.", "zh": "請先修正上面的錯誤。"},
    "built_ok": {"en": "Built and verified", "zh": "已建立並驗證"},
    "dlg_built_title": {"en": "Image built", "zh": "映像已建立"},
    "dlg_built_body": {
        "en": "Image written to:\n{path}\n\nIntegrity check passed.\n\n"
              "Next: step 4, \"Stage & launch updater\".",
        "zh": "映像已存到：\n{path}\n\n完整性檢查通過。\n\n"
              "下一步：第 4 區的「放入並啟動更新程式」。"},
    "dlg_failed_title": {"en": "Something went wrong", "zh": "發生錯誤"},

    # --- section 4: flash (section 5 before output and build were merged) --------------
    "sec_flash": {
        "en": "4. Flash with the official updater",
        "zh": "4. 用官方更新程式刷入"},
    "camsetup_label": {"en": "CameraSetup.exe:", "zh": "CameraSetup.exe："},
    "detect": {"en": "Detect", "zh": "自動偵測"},
    # the checkbox has its own row and shows the long text; ttk.Checkbutton cannot wrap, so
    # when the column is too narrow for it the GUI falls back to this short line (the long
    # text stays as the tooltip)
    "allow_same_version_short": {"en": "Allow re-flashing the same version",
                                 "zh": "允許重刷相同版本"},
    "allow_same_version": {
        "en": "Allow re-flashing the same version (patches CameraSetup.exe, keeps a .stock.exe backup)",
        "zh": "允許重刷相同版本（會修改 CameraSetup.exe，並保留備份）"},
    "stage_launch": {"en": "Stage & launch updater", "zh": "放入並啟動更新程式"},
    "flash_stock": {"en": "Flash stock firmware", "zh": "刷回原廠韌體"},
    "restore_exe": {"en": "Restore CameraSetup.exe", "zh": "還原 CameraSetup.exe"},
    "sec_log": {"en": "Log", "zh": "記錄"},
    "log_hint": {"en": "Newest line at the bottom", "zh": "最新的一行在最下面"},
    "log_clear": {"en": "Clear", "zh": "清除"},
    # right column, above the log (two-column layout)
    "desc_title": {"en": "Patch details", "zh": "Patch 說明"},
    "cli_copy": {"en": "Copy", "zh": "複製"},
    "cli_copied": {"en": "Copied", "zh": "已複製"},

    # --- dialogs ------------------------------------------------------------------------
    # shown when an experimental patch is ticked; {names} is a comma-separated list
    "dlg_exp_title": {"en": "Experimental patch", "zh": "Experimental patch"},
    "dlg_exp_body": {
        "en": "{names} is marked experimental. It is meant for research and has known "
              "problems or little testing; read its Limitations and Verification on "
              "the right before building.\n\nKeep it selected?",
        "zh": "{names} 標示為 experimental。它是為研究用途寫的，有已知問題或測試很少；"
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
              "  1. Back up the current data-bd73.bin as data-bd73.stock.bin.\n"
              "  2. Copy the patched image over data-bd73.bin.\n"
              "  3. Optionally patch CameraSetup.exe so it will re-flash.\n"
              "  4. Launch the official updater.\n\n"
              "Use the spare camera. Continue?",
        "zh": "接下來會：\n"
              "  1. 把目前的 data-bd73.bin 備份成 data-bd73.stock.bin。\n"
              "  2. 把 patch 映像複製覆蓋 data-bd73.bin。\n"
              "  3. 視勾選修改 CameraSetup.exe，讓它可以重刷。\n"
              "  4. 啟動官方更新程式。\n\n"
              "請使用備用相機。要繼續嗎？"},
    "err_missing_stock_title": {"en": "Missing input", "zh": "缺少輸入"},
    "err_missing_stock": {
        "en": "Select the stock data-bd73.bin first.",
        "zh": "請先選擇原廠 data-bd73.bin。"},
    # --- file dialogs and statuses ---------------------------------------------------------
    "ft_firmware": {"en": "Firmware image", "zh": "韌體映像"},
    "ft_all": {"en": "All files", "zh": "所有檔案"},
    "ft_camsetup": {"en": "CameraSetup", "zh": "CameraSetup"},
    "dlg_select_stock": {"en": "Select stock data-bd73.bin", "zh": "選擇原廠 data-bd73.bin"},
    "dlg_save_image": {"en": "Save patched image as", "zh": "另存 patch 映像為"},
    "dlg_select_camsetup": {"en": "Select CameraSetup.exe", "zh": "選擇 CameraSetup.exe"},
    "status_ready": {"en": "Ready", "zh": "就緒"},
    "status_building": {"en": "Building…", "zh": "建立中…"},
    "status_verifying": {"en": "Verifying…", "zh": "驗證中…"},
    "status_image_ok": {"en": "Image OK", "zh": "映像正常"},
    "status_failed": {"en": "Failed", "zh": "失敗"},
    "status_staging": {"en": "Staging…", "zh": "放入中…"},
    "status_launched": {"en": "Updater launched", "zh": "已啟動更新程式"},
    "status_restoring_exe": {"en": "Restoring updater…", "zh": "還原更新程式中…"},
    "status_exe_restored": {"en": "CameraSetup.exe restored", "zh": "已還原 CameraSetup.exe"},

    # --- more errors and confirmations (same wording as the original window) -----------------
    "err_not_found_title": {"en": "Not found", "zh": "找不到"},
    "err_not_found": {
        "en": "Could not find CameraSetup.exe.\nBrowse to the installed or extracted "
              "Blackmagic Camera Setup.",
        "zh": "找不到 CameraSetup.exe。\n請瀏覽到已安裝或已解壓縮的 Blackmagic Camera Setup。"},
    "err_missing_image_title": {"en": "Missing image", "zh": "缺少映像"},
    "err_need_image": {"en": "Build or select an image first.",
                       "zh": "請先建立或選擇映像。"},
    "err_need_build": {"en": "Build the patched image first.", "zh": "請先建立 patch 映像。"},
    "err_missing_updater_title": {"en": "Missing updater", "zh": "缺少更新程式"},
    "err_need_updater": {"en": "Select CameraSetup.exe.", "zh": "請選擇 CameraSetup.exe。"},
    "err_not_writable_title": {"en": "Folder is not writable", "zh": "資料夾不可寫入"},
    "err_not_writable": {
        "en": "{folder}\n\nWindows will not let this tool write data-bd73.bin there.\n"
              "Run the patcher as administrator, or use an extracted (writable) "
              "copy of Camera Setup.",
        "zh": "{folder}\n\nWindows 不允許這個工具在那裡寫入 data-bd73.bin。\n"
              "請以系統管理員身分執行，或改用解壓縮出來（可寫入）的 Camera Setup。"},
    "err_refusing_title": {"en": "Refusing", "zh": "拒絕執行"},
    "err_image_failed": {"en": "The patched image failed verification.",
                         "zh": "這個 patch 映像沒有通過驗證。"},
    # "Flash stock firmware" button: no build or Stage step needed
    "dlg_stock_title": {"en": "Flash stock firmware?", "zh": "要刷回原廠韌體嗎？"},
    "dlg_stock_body": {
        "en": "This will:\n"
              "  1. Copy the stock firmware over data-bd73.bin.\n"
              "  2. Optionally patch CameraSetup.exe so it will re-flash.\n"
              "  3. Launch the official updater.\n\n"
              "Stock firmware source:\n{source}\n\n"
              "If the camera was running RTC year base, its clock will read wrongly "
              "afterwards. Re-sync the time with the original Camera Setup (open the "
              "program first, then plug in the camera).\n\n"
              "Continue?",
        "zh": "接下來會：\n"
              "  1. 把原廠韌體複製覆蓋 data-bd73.bin。\n"
              "  2. 視勾選修改 CameraSetup.exe，讓它可以重刷。\n"
              "  3. 啟動官方更新程式。\n\n"
              "原廠韌體來源：\n{source}\n\n"
              "如果相機原本用了 RTC 年份基準，刷完後它的時間會讀錯。"
              "請用原版 Camera Setup 重新同步時間（先開程式再插相機）。\n\n"
              "要繼續嗎？"},
    "err_no_stock_title": {"en": "No stock firmware", "zh": "沒有原廠韌體"},
    "err_no_stock": {
        "en": "Could not find the stock firmware. Select the stock data-bd73.bin in "
              "step 1 (it must match the official Camera Setup 2.8.1 image), or flash "
              "once with this tool so that data-bd73.stock.bin exists next to "
              "CameraSetup.exe.",
        "zh": "找不到原廠韌體。請在第 1 步選擇原廠 data-bd73.bin（必須與官方 Camera Setup 2.8.1 的映像相符），"
              "或先用這個工具刷過一次，讓 CameraSetup.exe 旁邊有 data-bd73.stock.bin。"},
    "dlg_restore_exe_title": {"en": "Restore CameraSetup.exe?", "zh": "要還原 CameraSetup.exe 嗎？"},
    "dlg_restore_exe_body": {"en": "Replace CameraSetup.exe with its stock backup?",
                             "zh": "要用原廠備份取代 CameraSetup.exe 嗎？"},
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
