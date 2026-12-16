package app.dsh.mobile.engine

import android.content.Context
import android.util.Log
import org.json.JSONObject

/**
 * 扩展中心的 Linux 模式适配层（Ubuntu 24.04）。
 *
 * 不再维护 Termux→Alpine/Ubuntu 的包名映射表：每个条目在
 * `assets/linux/ubuntu-recipes.json` 里有一份明确配方：
 * id、apt 包集合、可选版本各自的包集合、安装命令和 dpkg 校验命令。
 * Linux 模式下状态/安装/卸载/健康检查都只读配方的包集合。
 *
 * 原生模式仍由 [ExtensionManager] 处理 Termux 扩展，本文件不参与。
 */
object LinuxExtensionBridge {

    private const val TAG = "LinuxExt"
    private const val RECIPE_ASSET = "linux/ubuntu-recipes.json"

    internal data class RecipeVersion(
        val id: String,
        val label: String,
        val packages: List<String>,
        val install: List<String>,
        val verify: List<String>,
        val unavailable: String?,
    )

    internal data class Recipe(
        val id: String,
        val packages: List<String>,
        val versions: List<RecipeVersion>,
        val install: List<String>,
        val verify: List<String>,
        val bins: List<String>,
        val partial: List<String>,
        val unavailable: String?,
    )

    private fun parseList(o: JSONObject, key: String): List<String> {
        val a = o.optJSONArray(key) ?: return emptyList()
        val out = ArrayList<String>(a.length())
        for (i in 0 until a.length()) {
            val s = a.optString(i).trim()
            if (s.isNotEmpty()) out.add(s)
        }
        return out
    }

    private fun parseRecipes(text: String): Map<String, Recipe> {
        val arr = JSONObject(text).getJSONArray("recipes")
        val out = HashMap<String, Recipe>(arr.length())
        for (i in 0 until arr.length()) {
            val o = arr.getJSONObject(i)
            val id = o.optString("id").trim()
            if (id.isEmpty()) continue
            val versions = ArrayList<RecipeVersion>()
            val va = o.optJSONArray("versions")
            if (va != null) {
                for (j in 0 until va.length()) {
                    val vo = va.getJSONObject(j)
                    versions.add(
                        RecipeVersion(
                            id = vo.optString("id").trim(),
                            label = vo.optString("label").trim(),
                            packages = parseList(vo, "packages"),
                            install = parseList(vo, "install"),
                            verify = parseList(vo, "verify"),
                            unavailable = vo.optString("unavailable").takeIf { it.isNotBlank() },
                        )
                    )
                }
            }
            out[id] = Recipe(
                id = id,
                packages = parseList(o, "packages"),
                versions = versions,
                install = parseList(o, "install"),
                verify = parseList(o, "verify"),
                bins = parseList(o, "bins"),
                partial = parseList(o, "partial"),
                unavailable = o.optString("unavailable").takeIf { it.isNotBlank() },
            )
        }
        return out
    }

    @Volatile
    private var cachedApp: Context? = null
    @Volatile
    private var cachedRecipes: Map<String, Recipe>? = null
    @Volatile
    private var testRecipes: Map<String, Recipe>? = null

    internal fun installTestRecipes(json: String) {
        testRecipes = parseRecipes(json)
    }

    internal fun installTestRecipes(recipes: Map<String, Recipe>) {
        testRecipes = recipes
    }

    internal fun clearTestRecipes() {
        testRecipes = null
    }

    private fun recipes(ctx: Context?): Map<String, Recipe>? {
        testRecipes?.let { return it }
        if (ctx == null) return null
        val app = ctx.applicationContext
        cachedRecipes?.let { if (cachedApp === app) return it }
        synchronized(this) {
            cachedRecipes?.let { if (cachedApp === app) return it }
            val loaded = parseRecipes(app.assets.open(RECIPE_ASSET).bufferedReader().use { it.readText() })
            cachedApp = app
            cachedRecipes = loaded
            return loaded
        }
    }

    private fun recipe(ctx: Context?, ext: ExtensionManager.Extension): Recipe? =
        recipes(ctx)?.get(ext.id)

    private fun recipeVersion(ctx: Context?, ext: ExtensionManager.Extension, versionId: String?): RecipeVersion? {
        if (versionId.isNullOrBlank()) return null
        return recipe(ctx, ext)?.versions?.firstOrNull { it.id == versionId }
    }

    /** 当前容器只有 Ubuntu。 */
    fun activeFamily(@Suppress("UNUSED_PARAMETER") ctx: Context): LinuxRootfsCatalog.Family =
        LinuxRootfsCatalog.Family.UBUNTU

    /**
     * 一条扩展在 Ubuntu 配方中的 apt 包列表。
     * [versionId] 为空表示默认版；未知版本返回空列表（用 [resolvePackages] 区分未知）。
     */
    fun packagesOf(
        ext: ExtensionManager.Extension,
        versionId: String? = null,
        @Suppress("UNUSED_PARAMETER") family: LinuxRootfsCatalog.Family = LinuxRootfsCatalog.Family.UBUNTU,
        ctx: Context? = null,
    ): List<String> {
        val r = recipe(ctx, ext) ?: return emptyList()
        if (versionId.isNullOrBlank()) return r.packages
        return r.versions.firstOrNull { it.id == versionId }?.packages ?: emptyList()
    }

    /** 该条目在 Ubuntu 下是否整体可装；null = 可装。 */
    fun unavailableReason(
        ext: ExtensionManager.Extension,
        family: LinuxRootfsCatalog.Family,
        versionId: String? = null,
        ctx: Context? = null,
    ): String? {
        val r = recipe(ctx, ext)
            ?: return "no Ubuntu recipe for this entry"
        if (r.unavailable != null && versionId.isNullOrBlank()) return r.unavailable
        if (!versionId.isNullOrBlank()) {
            if (ext.versions.none { it.id == versionId }) return "unknown version: $versionId"
            val v = r.versions.firstOrNull { it.id == versionId }
                ?: return "version $versionId is not in the Ubuntu recipe"
            if (v.packages.isEmpty()) return v.unavailable ?: "version $versionId has no Ubuntu packages"
            return null
        }
        if (r.packages.isEmpty()) return r.unavailable ?: "no packages in the Ubuntu recipe"
        return null
    }

    /** 可装、但有部分 Termux 包在 Ubuntu 中缺失时的提示。 */
    fun partialNote(
        ext: ExtensionManager.Extension,
        family: LinuxRootfsCatalog.Family,
        versionId: String? = null,
        ctx: Context? = null,
    ): String? {
        val r = recipe(ctx, ext) ?: return null
        if (r.partial.isEmpty()) return null
        return r.partial.joinToString(", ")
    }

    fun label(@Suppress("UNUSED_PARAMETER") family: LinuxRootfsCatalog.Family): String = "Ubuntu"

    /** 选中版本对应的 Ubuntu 包集合；未知版本返回 null（不能静默回落到默认版）。 */
    fun resolvePackages(
        ext: ExtensionManager.Extension,
        versionId: String?,
        family: LinuxRootfsCatalog.Family,
        ctx: Context? = null,
    ): List<String>? {
        val r = recipe(ctx, ext) ?: return emptyList()
        if (versionId.isNullOrBlank()) return r.packages
        val v = r.versions.firstOrNull { it.id == versionId } ?: return null
        return v.packages
    }

    /** 配方的安装命令（默认版或指定版本）；UI/诊断与探针共享同一份数据。 */
    fun installCommands(
        ext: ExtensionManager.Extension,
        versionId: String? = null,
        ctx: Context? = null,
    ): List<String> {
        val r = recipe(ctx, ext) ?: return emptyList()
        if (versionId.isNullOrBlank()) return r.install
        return r.versions.firstOrNull { it.id == versionId }?.install.orEmpty()
    }

    /** 配方的 dpkg 校验命令。 */
    fun verifyCommands(
        ext: ExtensionManager.Extension,
        versionId: String? = null,
        ctx: Context? = null,
    ): List<String> {
        val r = recipe(ctx, ext) ?: return emptyList()
        if (versionId.isNullOrBlank()) return r.verify
        return r.versions.firstOrNull { it.id == versionId }?.verify.orEmpty()
    }

    fun install(
        ctx: Context,
        ext: ExtensionManager.Extension,
        versionId: String? = null,
        onLine: ((String) -> Unit)? = null,
        option: LinuxRootfsCatalog.Option? = null,
    ): LinuxPackageManager.OpResult {
        val target = option ?: LinuxRootfsCatalog.active(ctx)
        unavailableReason(ext, target.family, versionId, ctx)?.let {
            return LinuxPackageManager.OpResult(false, emptyList(), "unavailable: $it")
        }
        val pkgs = resolvePackages(ext, versionId, target.family, ctx)
            ?: return LinuxPackageManager.OpResult(false, emptyList(), "version has no Ubuntu packages")
        if (pkgs.isEmpty()) {
            return LinuxPackageManager.OpResult(false, emptyList(), "no packages to install")
        }
        val recipeCmds = installCommands(ext, versionId, ctx)
        Log.i(TAG, "installing ${ext.id}${versionId?.let { ":$it" } ?: ""} as ${pkgs.joinToString(" ")}; recipe=${recipeCmds.joinToString(" ; ")}")
        return LinuxPackageManager.get(ctx).install(pkgs, onLine = onLine, option = target)
    }

    fun remove(
        ctx: Context,
        ext: ExtensionManager.Extension,
        versionId: String? = null,
        onLine: ((String) -> Unit)? = null,
        option: LinuxRootfsCatalog.Option? = null,
    ): LinuxPackageManager.OpResult {
        val target = option ?: LinuxRootfsCatalog.active(ctx)
        val pkgs = resolvePackages(ext, versionId, target.family, ctx)
            ?: return LinuxPackageManager.OpResult(false, emptyList(), "unknown version")
        if (pkgs.isEmpty()) {
            return LinuxPackageManager.OpResult(false, emptyList(), "no packages to remove")
        }
        return LinuxPackageManager.get(ctx).remove(pkgs, onLine = onLine, option = target)
    }

    fun state(
        ctx: Context,
        ext: ExtensionManager.Extension,
        installed: Map<String, String>? = null,
        versionId: String? = null,
        family: LinuxRootfsCatalog.Family = activeFamily(ctx),
    ): ExtensionManager.ExtState {
        if (ext.apkUrl.isNotBlank()) {
            val pkg = ext.apkPackage
            val installedApk = runCatching {
                ctx.packageManager.getInstalledPackages(0).any { it.packageName == pkg }
            }.getOrDefault(false)
            return if (installedApk) {
                ExtensionManager.ExtState.ACTIVATED
            } else {
                ExtensionManager.ExtState.NOT_DOWNLOADED
            }
        }
        if (unavailableReason(ext, family, versionId, ctx) != null) return ExtensionManager.ExtState.NOT_DOWNLOADED
        val pkgs = resolvePackages(ext, versionId, family, ctx)
            ?: return ExtensionManager.ExtState.NOT_DOWNLOADED
        if (pkgs.isEmpty()) return ExtensionManager.ExtState.NOT_DOWNLOADED
        val have = installed ?: LinuxPackageManager.get(ctx).installed()
        val present = pkgs.count { have.containsKey(it) }
        return when (present) {
            0 -> ExtensionManager.ExtState.NOT_DOWNLOADED
            pkgs.size -> ExtensionManager.ExtState.ACTIVATED
            else -> ExtensionManager.ExtState.DOWNLOADED
        }
    }

    fun inventory(
        ctx: Context,
        ext: ExtensionManager.Extension,
        installed: Map<String, String>? = null,
        @Suppress("UNUSED_PARAMETER") family: LinuxRootfsCatalog.Family = activeFamily(ctx),
    ): List<VersionPresence> = ExtensionVersionPlan.inventory(
        defaultPackages = packagesOf(ext, null, ctx = ctx),
        versions = ext.versions.map { it.id to packagesOf(ext, it.id, ctx = ctx) },
        installed = installed ?: LinuxPackageManager.get(ctx).installed(),
    )

    fun entryState(
        ctx: Context,
        ext: ExtensionManager.Extension,
        installed: Map<String, String>? = null,
        family: LinuxRootfsCatalog.Family = activeFamily(ctx),
    ): EntryState {
        if (ext.apkUrl.isNotBlank()) {
            return when (state(ctx, ext, installed, null, family)) {
                ExtensionManager.ExtState.ACTIVATED -> EntryState.COMPLETE
                ExtensionManager.ExtState.DOWNLOADED -> EntryState.PARTIAL
                ExtensionManager.ExtState.NOT_DOWNLOADED -> EntryState.NONE
            }
        }
        if (unavailableReason(ext, family, null, ctx) != null) return EntryState.NONE
        return ExtensionVersionPlan.state(inventory(ctx, ext, installed, family))
    }

    fun installedVersionId(
        ctx: Context,
        ext: ExtensionManager.Extension,
        installed: Map<String, String>? = null,
        prefer: String? = null,
        family: LinuxRootfsCatalog.Family = activeFamily(ctx),
    ): String? = ExtensionVersionPlan
        .installed(inventory(ctx, ext, installed, family), prefer)
        ?.versionId

    data class LinuxHealth(
        val ext: ExtensionManager.Extension,
        val entry: EntryState,
        val installedVersionId: String?,
        val repairVersionId: String?,
        val missingPackages: List<String>,
        val missingBins: List<String>,
    ) {
        val installed: Boolean get() = entry != EntryState.NONE
        val ok: Boolean get() = entry == EntryState.COMPLETE && missingBins.isEmpty()
    }

    fun health(
        catalog: List<ExtensionManager.Extension>,
        family: LinuxRootfsCatalog.Family,
        installed: Map<String, String>,
        missingBins: Map<String, List<String>> = emptyMap(),
        ctx: Context? = null,
    ): List<LinuxHealth> = catalog.map { ext ->
        val inv = ExtensionVersionPlan.inventory(
            defaultPackages = packagesOf(ext, null, ctx = ctx),
            versions = ext.versions.map { it.id to packagesOf(ext, it.id, ctx = ctx) },
            installed = installed,
        )
        val entry = ExtensionVersionPlan.state(inv)
        val complete = ExtensionVersionPlan.installed(inv)
        val partial = ExtensionVersionPlan.partial(inv)
        val target = if (entry == EntryState.PARTIAL) partial else complete
        val missing = if (entry == EntryState.PARTIAL && partial != null) {
            ExtensionVersionPlan.missingPackages(partial.packages, installed)
        } else emptyList()
        LinuxHealth(
            ext = ext,
            entry = entry,
            installedVersionId = complete?.versionId,
            repairVersionId = target?.versionId,
            missingPackages = missing,
            missingBins = missingBins[ext.id].orEmpty(),
        )
    }

    fun probeMissingBins(
        ctx: Context,
        catalog: List<ExtensionManager.Extension>,
        family: LinuxRootfsCatalog.Family,
        installed: Map<String, String>,
        option: LinuxRootfsCatalog.Option? = null,
    ): Map<String, List<String>> {
        val wanted = LinkedHashMap<String, MutableList<String>>()
        for (h in health(catalog, family, installed, ctx = ctx).filter { it.entry == EntryState.COMPLETE }) {
            val bins = recipe(ctx, h.ext)?.bins ?: h.ext.bins
            for (bin in bins) {
                if (bin.matches(Regex("[A-Za-z0-9._+-]+"))) {
                    wanted.getOrPut(bin) { mutableListOf() }.add(h.ext.id)
                }
            }
        }
        if (wanted.isEmpty()) return emptyMap()
        val script = wanted.keys.joinToString(" ") { b ->
            "command -v '$b' >/dev/null 2>&1 || echo '$b'"
        }
        val r = LinuxContainerRunner.get(ctx).run(
            "/bin/sh",
            listOf("-c", script),
            40_000L,
            option = option,
        )
        if (!r.ok) return emptyMap()
        val missingBins = r.stdout.lineSequence().map { it.trim() }.filter { it.isNotEmpty() }.toSet()
        val out = LinkedHashMap<String, MutableList<String>>()
        for (bin in missingBins) {
            wanted[bin]?.forEach { id -> out.getOrPut(id) { mutableListOf() }.add(bin) }
        }
        return out.mapValues { it.value.toList() }
    }

    fun installProgress(
        ext: ExtensionManager.Extension,
        installed: Map<String, String>,
        versionId: String? = null,
        family: LinuxRootfsCatalog.Family,
        ctx: Context? = null,
    ): Pair<Int, Int> {
        val pkgs = resolvePackages(ext, versionId, family, ctx) ?: return 0 to 0
        return pkgs.count { installed.containsKey(it) } to pkgs.size
    }

    fun allPackages(
        catalog: List<ExtensionManager.Extension>,
        family: LinuxRootfsCatalog.Family,
        ctx: Context? = null,
    ): List<String> {
        val out = LinkedHashSet<String>()
        for (e in catalog) {
            if (e.apkUrl.isNotBlank()) continue
            out += packagesOf(e, null, family, ctx)
            for (v in e.versions) out += packagesOf(e, v.id, family, ctx)
        }
        return out.toList()
    }

    fun describeForLog(catalog: List<ExtensionManager.Extension>, ctx: Context? = null): JSONObject =
        JSONObject().apply {
            put(
                "ubuntu",
                JSONObject().apply {
                    put("packages", allPackages(catalog, LinuxRootfsCatalog.Family.UBUNTU, ctx).size)
                    put("unavailableItems", catalog.count { unavailableReason(it, LinuxRootfsCatalog.Family.UBUNTU, null, ctx) != null })
                },
            )
        }
}
