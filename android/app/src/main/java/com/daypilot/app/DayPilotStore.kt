package com.daypilot.app

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build
import androidx.core.app.NotificationCompat
import org.json.JSONArray
import org.json.JSONObject

object DayPilotStore {
    private const val PREFS = "daypilot_prefs"
    private const val KEY_LOGS = "event_logs"
    private const val KEY_DIR = "caller_dir"
    const val CH_IMPORTANT = "daypilot_important"
    const val CH_CALLER = "daypilot_caller"
    const val CH_SMS = "daypilot_sms"

    fun ensureChannels(context: Context) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            nm.createNotificationChannel(
                NotificationChannel(CH_IMPORTANT, "Important Mail Alerts", NotificationManager.IMPORTANCE_HIGH)
            )
            nm.createNotificationChannel(
                NotificationChannel(CH_CALLER, "Unknown Caller ID", NotificationManager.IMPORTANCE_HIGH)
            )
            nm.createNotificationChannel(
                NotificationChannel(CH_SMS, "SMS Split Alerts", NotificationManager.IMPORTANCE_DEFAULT)
            )
        }
    }

    fun notify(context: Context, channelId: String, id: Int, title: String, text: String) {
        ensureChannels(context)
        val nm = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val builder = NotificationCompat.Builder(context, channelId)
            .setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setAutoCancel(true)
        nm.notify(id, builder.build())
    }

    fun addLog(context: Context, kind: String, category: String, title: String, detail: String) {
        val sp = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val arr = try { JSONArray(sp.getString(KEY_LOGS, "[]")) } catch (_: Exception) { JSONArray() }
        val next = JSONArray()
        next.put(
            JSONObject()
                .put("kind", kind)
                .put("category", category)
                .put("title", title)
                .put("detail", detail)
                .put("ts", System.currentTimeMillis())
        )
        for (i in 0 until minOf(arr.length(), 49)) {
            next.put(arr.getJSONObject(i))
        }
        sp.edit().putString(KEY_LOGS, next.toString()).apply()
    }

    fun getLogs(context: Context): List<JSONObject> {
        val sp = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val arr = try { JSONArray(sp.getString(KEY_LOGS, "[]")) } catch (_: Exception) { JSONArray() }
        return List(arr.length()) { arr.getJSONObject(it) }
    }

    fun saveCaller(context: Context, info: CallerInfo) {
        val sp = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val obj = try { JSONObject(sp.getString(KEY_DIR, "{}")) } catch (_: Exception) { JSONObject() }
        obj.put(
            info.number,
            JSONObject()
                .put("name", info.name)
                .put("place", info.place)
                .put("operator", info.operator)
                .put("spamRisk", info.spamRisk)
        )
        sp.edit().putString(KEY_DIR, obj.toString()).apply()
    }

    fun findCaller(context: Context, normalized: String): CallerInfo? {
        val sp = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val obj = try { JSONObject(sp.getString(KEY_DIR, "{}")) } catch (_: Exception) { return null }
        val item = obj.optJSONObject(normalized) ?: return null
        return CallerInfo(
            number = normalized,
            name = item.optString("name", "Unknown Caller"),
            place = item.optString("place", "India"),
            operator = item.optString("operator", "Mobile"),
            spamRisk = item.optString("spamRisk", "LOW")
        )
    }
}
