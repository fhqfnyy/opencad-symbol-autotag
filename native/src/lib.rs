//! Native docked UI. Only the insertion bridge runs without a window.
use ocs_plugin_api::ipc::protocol::PluginRequest;
use ocs_plugin_api::{
    dialog::{DialogControl as C, DialogValue, PanelDef, PanelStyle},
    host::{BuiltinPlugin, HostApi},
    manifest::{ApiVersion, PluginManifest},
    ribbon::{CadModule, IconKind, ModuleEvent, RibbonGroup, RibbonItem, ToolDef},
};
use serde::Deserialize;
use std::{
    collections::{BTreeSet, HashMap},
    path::PathBuf,
    process::Command,
    sync::{Mutex, OnceLock},
};

const ID: &str = "fhqfnyy.symbol_library";
const PANEL: &str = "ocsl_library";
static MANIFEST: PluginManifest = PluginManifest {
    id: ID,
    name: "中文专业符号图库",
    version: "0.2.5",
    description: "分类树、图标、预览与符号插入",
    api_version: ApiVersion::CURRENT,
    ribbon_order: 70,
    xdata_apps: &[],
    command_prefixes: &["OCSL_"],
};
#[derive(Clone, Deserialize)]
struct Symbol {
    name: String,
    block: String,
    file: String,
    preview: String,
    prefix: String,
    category: Vec<String>,
}
#[derive(Default, Deserialize)]
struct Config {
    #[serde(default)]
    symbols: Vec<Symbol>,
    #[serde(default)]
    python: String,
    #[serde(default)]
    bridge: String,
}
struct State {
    config: Config,
    categories: Vec<Vec<String>>,
    expanded: BTreeSet<Vec<String>>,
    category: Vec<String>,
    query: String,
    page: usize,
    page_size: usize,
    selected: usize,
    error: String,
}
impl State {
    fn load() -> Self {
        let config_path = config_path();
        let (config, error) = match std::fs::read_to_string(&config_path)
            .map_err(|e| e.to_string())
            .and_then(|s| serde_json::from_str::<Config>(&s).map_err(|e| e.to_string()))
        {
            Ok(c) => (c, String::new()),
            Err(e) => (
                Config::default(),
                format!("请安装图库配置：{} ({e})", config_path.display()),
            ),
        };
        let mut cats = BTreeSet::new();
        for s in &config.symbols {
            for n in 1..=s.category.len() {
                cats.insert(s.category[..n].to_vec());
            }
        }
        Self {
            config,
            categories: cats.into_iter().collect(),
            expanded: BTreeSet::new(),
            category: vec![],
            query: String::new(),
            page: 0,
            page_size: load_page_size(),
            selected: 0,
            error,
        }
    }
    fn matches(&self) -> Vec<usize> {
        self.config
            .symbols
            .iter()
            .enumerate()
            .filter(|(_, s)| {
                s.category.starts_with(&self.category)
                    && self.query.split_whitespace().all(|word| {
                        format!(
                            "{} {} {} {}",
                            s.name,
                            s.block,
                            s.prefix,
                            s.category.join(" ")
                        )
                        .to_lowercase()
                        .contains(&word.to_lowercase())
                    })
            })
            .map(|(i, _)| i)
            .collect()
    }
    fn panel(&self) -> PanelDef {
        let mut tree = vec![button("OCSL_ALL", "全部符号")];
        for (i, cat) in self.categories.iter().enumerate() {
            if (1..cat.len()).all(|n| self.expanded.contains(&cat[..n])) {
                let children = self
                    .categories
                    .iter()
                    .any(|c| c.len() > cat.len() && c.starts_with(cat));
                let icon = if children {
                    if self.expanded.contains(cat) {
                        "▾"
                    } else {
                        "▸"
                    }
                } else {
                    "·"
                };
                let mark = if *cat == self.category { "● " } else { "" };
                tree.push(button(
                    &format!("OCSL_CAT_{i}"),
                    &format!(
                        "{}{}{} {}",
                        "　".repeat(cat.len() - 1),
                        mark,
                        icon,
                        cat.last().unwrap()
                    ),
                ));
            }
        }
        let matches = self.matches();
        let mut content = vec![];
        content.push(C::Text {
            id: "ocsl_query".into(),
            label: "搜索名称 / 代号".into(),
            default: self.query.clone(),
        });
        content.push(C::row(vec![
            button("OCSL_SEARCH", "搜索"),
            button("OCSL_CLEAR", "清空"),
        ]));
        content.push(C::row(
            [24, 48, 96]
                .iter()
                .map(|size| {
                    button(
                        &format!("OCSL_SIZE_{size}"),
                        &format!(
                            "{}{size}/页",
                            if *size == self.page_size { "●" } else { "" }
                        ),
                    )
                })
                .collect(),
        ));
        content.push(label(
            "ocsl_count",
            &format!(
                "{} 个符号 · 第 {}/{} 页",
                matches.len(),
                self.page + 1,
                ((matches.len() + self.page_size - 1) / self.page_size).max(1)
            ),
        ));
        for group in matches
            .iter()
            .skip(self.page * self.page_size)
            .take(self.page_size)
            .collect::<Vec<_>>()
            .chunks(3)
        {
            let cards = group
                .iter()
                .map(|&&i| {
                    let s = &self.config.symbols[i];
                    C::column(vec![
                        svg(&format!("ocsl_icon_{i}"), &s.preview, 48.0),
                        button(
                            &format!("OCSL_PICK_{i}"),
                            &format!("{}{}", if self.selected == i { "● " } else { "" }, s.name),
                        ),
                    ])
                })
                .collect();
            content.push(C::row(cards));
        }
        content.push(C::row(vec![
            button("OCSL_PREV", "上一页"),
            button("OCSL_NEXT", "下一页"),
        ]));
        content.push(label("ocsl_status", &self.error));
        PanelDef::new(PANEL, "中文专业符号图库")
            .with_width(560.0)
            .with_style(PanelStyle::Form)
            .with_command("OCSL_LIBRARY")
            .with_control(C::Row {
                controls: vec![C::column(tree), C::column(content)],
                align_h: None,
                align_v: Some(ocs_plugin_api::dialog::VerticalAlign::Top),
            })
    }
}
fn config_path() -> PathBuf {
    PathBuf::from(std::env::var_os("APPDATA").unwrap_or_default())
        .join("OpenCADStudio/plugins")
        .join(ID)
        .join("library.json")
}
fn settings_path() -> PathBuf {
    config_path().with_file_name("browser-settings.json")
}
fn load_page_size() -> usize {
    std::fs::read_to_string(settings_path())
        .ok()
        .and_then(|s| serde_json::from_str::<serde_json::Value>(&s).ok())
        .and_then(|v| v.get("page_size").and_then(|n| n.as_u64()))
        .filter(|n| [24, 48, 96].contains(n))
        .unwrap_or(48) as usize
}
fn button(cmd: &str, text: &str) -> C {
    C::Button {
        id: cmd.to_lowercase(),
        label: text.into(),
        action: Some(cmd.into()),
        align_h: None,
        width: None,
    }
}
fn label(id: &str, text: &str) -> C {
    C::Label {
        id: id.into(),
        text: text.into(),
        align_h: None,
    }
}
fn svg(id: &str, path: &str, height: f32) -> C {
    C::Svg{id:id.into(),svg:std::fs::read_to_string(path).unwrap_or_else(|_|"<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"100\" height=\"60\"><text x=\"5\" y=\"30\">No preview</text></svg>".into()),height:Some(height)}
}
struct LibraryModule;
impl CadModule for LibraryModule {
    fn id(&self) -> &'static str {
        "ocsl"
    }
    fn title(&self) -> &'static str {
        "专业图库"
    }
    fn ribbon_groups(&self) -> &[RibbonGroup] {
        static G: OnceLock<Vec<RibbonGroup>> = OnceLock::new();
        G.get_or_init(||vec![RibbonGroup{title:"中文标准符号",tools:vec![RibbonItem::LargeTool(ToolDef{id:"OCSL_LIBRARY",label:"树形图库",icon:IconKind::Svg(b"<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"16\" height=\"16\" viewBox=\"0 0 16 16\"><path d=\"M2.5 2.5v11m0-8h5m-5 7h5\" stroke=\"#ffffff\" fill=\"none\"/><path d=\"M8 3h6v5H8zM8 10h6v5H8z\" fill=\"#4a9eff\"/></svg>"),event:ModuleEvent::Command("OCSL_LIBRARY".into())})]}])
    }
}
struct Library {
    state: Mutex<State>,
}
impl Library {
    fn new() -> Self {
        Self {
            state: Mutex::new(State::load()),
        }
    }
}
impl BuiltinPlugin for Library {
    fn manifest(&self) -> &'static PluginManifest {
        &MANIFEST
    }
    fn ribbon(&self) -> Box<dyn CadModule> {
        Box::new(LibraryModule)
    }
    fn on_load(&mut self, host: &mut dyn HostApi) {
        if let Ok(s) = self.state.lock() {
            host.register_panel(s.panel());
        }
    }
    fn dispatch(&self, host: &mut dyn HostApi, cmd: &str) -> bool {
        if !cmd.starts_with("OCSL_") {
            return false;
        }
        let Ok(mut s) = self.state.lock() else {
            return true;
        };
        if cmd == "OCSL_LIBRARY" {
            host.register_panel(s.panel());
            host.toggle_panel(PANEL, Some(true));
            return true;
        }
        if let Some(index) = cmd
            .strip_prefix("OCSL_CAT_")
            .and_then(|x| x.parse::<usize>().ok())
        {
            if let Some(cat) = s.categories.get(index).cloned() {
                s.category = cat.clone();
                s.page = 0;
                if !s.expanded.remove(&cat) {
                    s.expanded.insert(cat);
                }
                if let Some(i) = s.matches().first() {
                    s.selected = *i;
                }
            }
        } else if let Some(i) = cmd
            .strip_prefix("OCSL_PICK_")
            .and_then(|x| x.parse::<usize>().ok())
        {
            if i < s.config.symbols.len() {
                s.selected = i;
            }
        } else if let Some(size) = cmd
            .strip_prefix("OCSL_SIZE_")
            .and_then(|s| s.parse::<usize>().ok())
        {
            if [24, 48, 96].contains(&size) {
                s.page_size = size;
                s.page = 0;
                if let Err(error) =
                    std::fs::write(settings_path(), format!("{{\"page_size\":{size}}}\n"))
                {
                    s.error = format!("已切换显示数量，但设置未保存：{error}");
                }
            }
        } else {
            match cmd {
                "OCSL_ALL" => {
                    s.category.clear();
                    s.page = 0;
                }
                "OCSL_SEARCH" => {
                    if let Ok(snapshot) = host.panel_snapshot(PANEL) {
                        if let Some(DialogValue::Text(text)) = snapshot.values.get("ocsl_query") {
                            s.query = text.clone();
                            s.category.clear();
                            s.page = 0;
                            if let Some(i) = s.matches().first() {
                                s.selected = *i;
                            }
                        }
                    }
                }
                "OCSL_CLEAR" => {
                    s.query.clear();
                    s.page = 0;
                }
                "OCSL_PREV" => {
                    s.page = s.page.saturating_sub(1);
                }
                "OCSL_NEXT" => {
                    if (s.page + 1) * s.page_size < s.matches().len() {
                        s.page += 1;
                    }
                }
                "OCSL_INSERT" => {
                    if let Some(row) = s.config.symbols.get(s.selected) {
                        let tab_id = match host.panel_snapshot(PANEL) {
                            Ok(snapshot) => snapshot.tab_id,
                            Err(e) => {
                                host.push_info(&e);
                                return true;
                            }
                        };
                        let mut command = Command::new(&s.config.python);
                        command
                            .arg(&s.config.bridge)
                            .arg("--config")
                            .arg(config_path())
                            .arg("--block")
                            .arg(&row.block)
                            .arg("--document-id")
                            .arg(tab_id.to_string())
                            .env("PYTHONIOENCODING", "utf-8");
                        #[cfg(windows)]
                        {
                            use std::os::windows::process::CommandExt;
                            command.creation_flags(0x08000000);
                        }
                        let sender = host.plugin_request_sender();
                        host.update_panel(
                            PANEL,
                            HashMap::from([(
                                "ocsl_status".into(),
                                DialogValue::Text("请在绘图区选择插入点；Esc取消。".into()),
                            )]),
                        );
                        std::thread::spawn(move || {
                            let message = match command.output() {
                                Ok(output) => {
                                    String::from_utf8_lossy(&output.stdout).trim().to_string()
                                }
                                Err(e) => format!("插入服务无法启动：{e}"),
                            };
                            if let Some(sender) = sender {
                                let _ = sender.request(PluginRequest::UpdatePanel {
                                    panel_id: PANEL.into(),
                                    values: HashMap::from([(
                                        "ocsl_status".into(),
                                        DialogValue::Text(message),
                                    )]),
                                });
                            }
                        });
                    }
                    return true;
                }
                _ => return false,
            }
        }
        host.register_panel(s.panel());
        host.toggle_panel(PANEL, Some(true));
        drop(s);
        if cmd.starts_with("OCSL_PICK_") {
            self.dispatch(host, "OCSL_INSERT")
        } else {
            true
        }
    }
}
ocs_plugin_api::export_plugin!(Library::new());

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn search_and_buttons_have_distinct_control_ids() {
        let state = State {
            config: Config {
                symbols: vec![Symbol {
                    name: "泵".into(),
                    block: "PUMP".into(),
                    file: "pump.dxf".into(),
                    preview: String::new(),
                    prefix: "P".into(),
                    category: vec!["P&ID".into()],
                }],
                ..Config::default()
            },
            categories: vec![vec!["P&ID".into()]],
            expanded: BTreeSet::new(),
            category: vec![],
            query: String::new(),
            page: 0,
            page_size: 48,
            selected: 0,
            error: String::new(),
        };
        fn visit(controls: &[C], ids: &mut BTreeSet<String>) {
            for control in controls {
                if let Some(id) = control.id() {
                    assert!(ids.insert(id.to_owned()), "duplicate control id: {id}");
                }
                match control {
                    C::Row { controls, .. }
                    | C::Column { controls, .. }
                    | C::Fields { controls, .. } => visit(controls, ids),
                    _ => {}
                }
            }
        }
        visit(&state.panel().controls, &mut BTreeSet::new());
        let mut ids = BTreeSet::new();
        visit(&state.panel().controls, &mut ids);
        // One dock owns both columns. Never turn the tree into a second panel.
        let panel = state.panel();
        assert_eq!(panel.id, "ocsl_library");
        let [C::Row { controls, .. }] = panel.controls.as_slice() else {
            panic!("tree and gallery must share one horizontal palette");
        };
        assert_eq!(controls.len(), 2);
        assert!(controls.iter().all(|c| matches!(c, C::Column { .. })));
        assert!(ids.contains("ocsl_all"));
        assert!(ids.contains("ocsl_query"));
        assert!(!ids.contains("ocsl_preview"));
        assert!(!ids.contains("ocsl_preview_title"));
    }

    #[test]
    fn larger_pages_do_not_skip_or_repeat_symbols() {
        let mut state = State {
            config: Config {
                symbols: (0..100)
                    .map(|i| Symbol {
                        name: format!("泵{i}"),
                        block: format!("PUMP_{i}"),
                        file: String::new(),
                        preview: String::new(),
                        prefix: "P".into(),
                        category: vec![],
                    })
                    .collect(),
                ..Config::default()
            },
            categories: vec![],
            expanded: BTreeSet::new(),
            category: vec![],
            query: String::new(),
            page: 0,
            page_size: 48,
            selected: 0,
            error: String::new(),
        };
        fn icons(controls: &[C], result: &mut Vec<usize>) {
            for control in controls {
                if let Some(i) = control
                    .id()
                    .and_then(|id| id.strip_prefix("ocsl_icon_"))
                    .and_then(|id| id.parse().ok())
                {
                    result.push(i);
                }
                match control {
                    C::Row { controls, .. } | C::Column { controls, .. } => icons(controls, result),
                    _ => {}
                }
            }
        }
        for (page, expected) in [
            (0, (0..48).collect::<Vec<_>>()),
            (1, (48..96).collect()),
            (2, (96..100).collect()),
        ] {
            state.page = page;
            let mut actual = vec![];
            icons(&state.panel().controls, &mut actual);
            assert_eq!(actual, expected);
        }
        state.page = 0;
        state.page_size = 96;
        let mut actual = vec![];
        icons(&state.panel().controls, &mut actual);
        assert_eq!(actual, (0..96).collect::<Vec<_>>());
    }
}
