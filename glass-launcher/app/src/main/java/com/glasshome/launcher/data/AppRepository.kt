package com.glasshome.launcher.data

import android.content.ComponentName
import android.content.Context
import android.content.pm.LauncherApps
import android.graphics.Bitmap
import android.graphics.BitmapShader
import android.graphics.Paint
import android.graphics.Shader
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Path
import android.graphics.Rect
import android.graphics.drawable.AdaptiveIconDrawable
import android.graphics.drawable.Drawable
import android.os.Handler
import android.os.Looper
import android.os.UserHandle
import android.os.UserManager
import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

@Immutable
data class AppInfo(
    val key: String,
    val label: String,
    val component: ComponentName,
    val user: UserHandle,
    val icon: ImageBitmap,
    val category: Int = -1,
    val installed: Long = 0L,
)

/** Loads every launchable app and keeps the list fresh as apps are installed or removed. */
class AppRepository(private val context: Context, private val scope: CoroutineScope, private var shape: IconShape) {
    private val launcherApps = context.getSystemService(LauncherApps::class.java)
    private val userManager = context.getSystemService(UserManager::class.java)
    private val iconCache = HashMap<String, ImageBitmap>()
    private val _apps = MutableStateFlow<List<AppInfo>>(emptyList())
    val apps: StateFlow<List<AppInfo>> = _apps
    private var job: Job? = null
    private val iconPx = (context.resources.displayMetrics.density * 84).toInt().coerceIn(128, 256)

    private val callback = object : LauncherApps.Callback() {
        override fun onPackageRemoved(packageName: String, user: UserHandle) = reload(packageName)
        override fun onPackageAdded(packageName: String, user: UserHandle) = reload(packageName)
        override fun onPackageChanged(packageName: String, user: UserHandle) = reload(packageName)
        override fun onPackagesAvailable(packageNames: Array<out String>, user: UserHandle, replacing: Boolean) {
            packageNames.forEach { invalidate(it) }
            reload(null)
        }
        override fun onPackagesUnavailable(packageNames: Array<out String>, user: UserHandle, replacing: Boolean) {
            packageNames.forEach { invalidate(it) }
            reload(null)
        }
    }

    fun start() {
        launcherApps.registerCallback(callback, Handler(Looper.getMainLooper()))
        reload(null)
    }

    fun stop() {
        launcherApps.unregisterCallback(callback)
    }

    private fun invalidate(pkg: String) {
        synchronized(iconCache) { iconCache.keys.removeAll { it.startsWith("$pkg/") } }
    }

    /** Re-renders every icon with a new outline. */
    fun setShape(newShape: IconShape) {
        if (newShape == shape) return
        shape = newShape
        synchronized(iconCache) { iconCache.clear() }
        reload(null)
    }

    fun reload(changedPackage: String?) {
        if (changedPackage != null) invalidate(changedPackage)
        job?.cancel()
        job = scope.launch(Dispatchers.Default) {
            val density = context.resources.displayMetrics.densityDpi
            val list = launcherApps.profiles.flatMap { user ->
                runCatching { launcherApps.getActivityList(null, user) }.getOrDefault(emptyList())
                    .map { it to user }
            }.filter { (info, _) -> info.componentName.packageName != context.packageName }
                .mapNotNull { (info, user) -> runCatching {
                    val key = info.componentName.flattenToShortString() + "#" + userManager.getSerialNumberForUser(user)
                    val icon = synchronized(iconCache) { iconCache[key] } ?: run {
                        val drawable = runCatching { info.getIcon(density) }.getOrNull()
                            ?: context.packageManager.defaultActivityIcon
                        (
                            runCatching { IconRenderer.render(drawable, iconPx, shape) }.getOrNull()
                                ?: IconRenderer.render(context.packageManager.defaultActivityIcon, iconPx, shape)
                            ).asImageBitmap().also {
                            synchronized(iconCache) { iconCache[key] = it }
                        }
                    }
                    AppInfo(
                        key, info.label?.toString() ?: info.componentName.packageName, info.componentName, user, icon,
                        category = runCatching { info.applicationInfo.category }.getOrDefault(-1),
                        installed = runCatching { info.firstInstallTime }.getOrDefault(0L),
                    )
                }.getOrNull() }
                .sortedWith(compareBy(String.CASE_INSENSITIVE_ORDER) { it.label })
            _apps.value = list
        }
    }
}

/** Renders any app icon as an iOS-style rounded square. */
object IconRenderer {
    fun render(drawable: Drawable, size: Int, shape: IconShape = IconShape.Default): Bitmap {
        // 1) Paint the full square icon.
        val content = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(content)
        if (drawable is AdaptiveIconDrawable) {
            // Adaptive layers are 108dp with the visible 72dp in the middle.
            val inset = (size * 0.25f).toInt()
            val bounds = Rect(-inset, -inset, size + inset, size + inset)
            val bg = drawable.background
            if (bg != null) {
                bg.bounds = bounds
                bg.draw(canvas)
            } else {
                canvas.drawColor(Color.WHITE)
            }
            drawable.foreground?.let {
                it.bounds = bounds
                it.draw(canvas)
            }
        } else {
            canvas.drawColor(Color.WHITE)
            val pad = (size * 0.14f).toInt()
            drawable.setBounds(pad, pad, size - pad, size - pad)
            drawable.draw(canvas)
        }

        // 2) Cut it to the chosen outline with a smooth, anti-aliased edge.
        val s = size.toFloat()
        val pts = shape.points()
        val outline = Path().apply {
            if (pts == null) {
                val r = s * shape.cornerFraction
                addRoundRect(0f, 0f, s, s, r, r, Path.Direction.CW)
            } else {
                pts.forEachIndexed { i, (x, y) -> if (i == 0) moveTo(x * s, y * s) else lineTo(x * s, y * s) }
                close()
            }
        }
        val out = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
        val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG).apply {
            shader = BitmapShader(content, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP)
        }
        Canvas(out).drawPath(outline, paint)
        content.recycle()
        out.prepareToDraw()
        return out
    }
}
