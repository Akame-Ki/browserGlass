import QtQuick
import qs.Common
import qs.Services
import "components/logic.js" as Logic
import "components/launcher.js" as Launcher

// The launcher's glass commands, asked for in a phrase ("verre off", "exclude
// this site", "plus transparent") or with a shortcut ("glass", "gs";
// components/launcher.js has the grammar). DMS asks for items with the raw
// query (the daemon saves noTrigger: true) and runs the one picked; the
// daemon does the work (glassCommand(), launcherAction()) and knows the
// current site (siteFor(): it asks for an update once an answer is back,
// which DMS's Browse view with an empty query ignores; meanwhile an older
// answer for the same window is shown, provisional).
Item {
    id: root

    property var pluginService: null
    property string pluginId: "browserGlass"
    property string trigger: "glass"

    signal itemsChanged

    readonly property var service: root.pluginService || PluginService

    function daemon() {
        const d = root.service.pluginDaemonInstances ? root.service.pluginDaemonInstances[Logic.PLUGIN_ID] : null;
        return d || null;
    }

    function setting(key, fallback) {
        return root.service.loadPluginData(Logic.PLUGIN_ID, key, fallback);
    }

    function tr(text, arg) {
        const t = I18n.trFor("browserGlass", text);
        return arg ? t.arg(arg) : t;
    }

    function getItems(query) {
        // The plugin view (Browse entry, Plugins tab) also takes the bare
        // command words and lists every site: only the call stack tells it
        // from the global search, read only when the query is not ours or
        // lists the sites (cheaper than any guard on the text)
        let q = Launcher.queryFor(query, false);
        let view = false;
        if ((q === null || q.list) && Launcher.fromPluginView(new Error().stack)) {
            view = true;
            q = Launcher.queryFor(query, true);
        }
        if (q === null)
            return [];
        const d = root.daemon();
        const state = {
            "site": Launcher.needsSite(q) && d ? d.siteFor(true) : null,
            "excludedSites": root.setting("excludedSites", []),
            "glassEnabled": root.setting("glassEnabled", true) !== false,
            "opacityOverride": root.setting("opacityOverride", false) === true,
            "opacity": root.setting("opacity", 85),
            "status": root.service.getGlobalVar(Logic.PLUGIN_ID, "status", null),
            "lastSync": root.service.getGlobalVar(Logic.PLUGIN_ID, "lastSync", null),
            "glassActive": root.service.getGlobalVar(Logic.PLUGIN_ID, "glassActive", false) === true
        };
        return Launcher.queryItems(q, state, view).map(it => Object.assign({}, it, {
                "name": it.nameTr ? root.tr(it.name, it.nameArg) : it.name,
                "comment": [it.comment ? root.tr(it.comment, it.commentArg) : ""].concat(it.commentMore.map(p => root.tr(p[0], p[1]))).filter(x => x !== "").join(" · ")
            }));
    }

    // What PluginService.togglePlugin() calls (dms ipc call plugins toggle
    // browserGlass): with a launcher component it picks this instance over
    // the daemon, so this forwards to the daemon's toggle()
    function toggle() {
        const d = root.daemon();
        return d ? d.toggle() : false;
    }

    function executeItem(item) {
        const d = root.daemon();
        if (!item || !d)
            return;
        if (item.bgSite)
            d.launcherAction(Object.assign({}, item.bgSite, {
                "kind": item.bgCmd
            }));
        else if (item.bgCmd !== "none")
            d.glassCommand(item.bgValue !== null && item.bgValue !== undefined ? item.bgCmd + " " + item.bgValue : item.bgCmd);
    }
}
