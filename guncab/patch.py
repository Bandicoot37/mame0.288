from pathlib import Path

def replace(path, old, new):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    if s.count(old) != 1:
        raise RuntimeError(f"Unexpected source: {path}: {old[:80]}")
    p.write_text(s.replace(old, new), encoding="utf-8")

ui = "src/frontend/mame/ui/ui.cpp"
replace(ui, "bool show_gameinfo = !machine().options().skip_gameinfo();", "bool show_gameinfo = false;")
replace(ui, "bool show_warnings = true;", "bool show_warnings = false;")
replace(ui, "messagebox_text.assign(text);", "messagebox_text.clear();")
 
# Global crosshair size (1.0 = original MAME size).
emuopts = "src/emu/emuopts.cpp"
replace(emuopts,
    '{ OPTION_CROSSHAIRPATH,                              "crosshair", core_options::option_type::MULTIPATH,  "path to crosshair files" },',
    '{ OPTION_CROSSHAIRPATH,                              "crosshair", core_options::option_type::MULTIPATH,  "path to crosshair files" },\\n\\t{ "crosshair_scale(0.1-3.0)",                   "1.0",       core_options::option_type::FLOAT,      "global crosshair size multiplier (1.0 = original size)" },')

crosshair = "src/emu/crsshair.cpp"
replace(crosshair,
    'container.add_quad(m_x - 0.03f, m_y - 0.04f, m_x + 0.03f, m_y + 0.04f,',
    'const float scale = m_machine.options().float_value("crosshair_scale");\\n\\tcontainer.add_quad(m_x - 0.03f * scale, m_y - 0.04f * scale, m_x + 0.03f * scale, m_y + 0.04f * scale,')


win = "src/osd/windows/winmain.cpp"
p = Path(win)
s = p.read_text(encoding="utf-8")
start = s.index("class winui_output_error : public osd_output")
end = s.index("\n};", start)+3
s = s[:start]+'''class winui_output_error : public osd_output
{
public:
    virtual void output_callback(osd_output_channel channel, const util::format_argument_pack<char> &args) override
    {
        if (channel == OSD_OUTPUT_CHANNEL_ERROR || channel == OSD_OUTPUT_CHANNEL_WARNING)
        {
            static std::mutex mutex;
            std::lock_guard<std::mutex> guard(mutex);
            std::ofstream log("guncab-errors.log", std::ios::app);
            if (log)
                util::stream_format(log, args);
        }
        else
            chain_output(channel, args);
    }
};'''+s[end:]
p.write_text("#include <fstream>\n"+s, encoding="utf-8")
replace(win, "if (!is_console)\n\t\t{\n\t\t\t// if we are a GUI app, output errors to message boxes\n\t\t\tosd_output::push(&winerror);", "osd_output::push(&winerror);\n\t\tif (!is_console)\n\t\t{")
replace(win, "if (!is_console)\n\t\t\tosd_output::pop(&winerror);", "osd_output::pop(&winerror);")

cheat = "src/frontend/mame/cheat.cpp"
p = Path(cheat)
p.write_text("#include <fstream>\n"+p.read_text(encoding="utf-8"), encoding="utf-8")
replace(cheat, "void cheat_manager::frame_update()\n{", '''void cheat_manager::frame_update()
{
    // Guncab: exact cheat descriptions, one per line, on first frame.
    if (!m_framecount && !m_disabled)
    {
        std::ifstream input(std::string("autocheat/") + machine().basename() + ".txt");
        std::string line;
        while (std::getline(input, line))
        {
            if (!line.empty() && line.back() == '\\r')
                line.pop_back();
            if (line.empty() || line[0] == '#')
                continue;
            bool found = false;
            for (auto &cheat : m_cheatlist)
            {
                if (line == cheat->description())
                {
                    std::string desc, state;
                    uint32_t flags;
                    cheat->menu_text(desc, state, flags);
                    if (state == "Off")
                        cheat->select_next_state();
                    else if (state == "Set")
                        cheat->activate();
                    found = true;
                    break;
                }
            }
            if (!found)
                osd_printf_warning("Guncab: cheat not found: %s\\n", line.c_str());
        }
    }''')
