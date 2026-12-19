package com.radiantiraq.armor

import android.app.job.JobParameters
import android.app.job.JobService

/** The scheduled visit: ask Armor for a check, run it off the main thread, and say when it is done. */
class CheckJob : JobService() {
    override fun onStartJob(params: JobParameters): Boolean {
        Thread {
            Runner.poll(applicationContext)
            jobFinished(params, false)
        }.start()
        return true
    }

    override fun onStopJob(params: JobParameters): Boolean = true
}
