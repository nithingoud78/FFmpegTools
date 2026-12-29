package com.filemorph.app;

import android.graphics.SurfaceTexture;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.media.MediaMetadataRetriever;
import android.media.MediaMuxer;
import android.opengl.EGL14;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLExt;
import android.opengl.EGLSurface;
import android.opengl.GLES11Ext;
import android.opengl.GLES20;
import android.opengl.Matrix;
import android.view.Surface;

import org.json.JSONObject;

import java.io.File;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Pure Android SDK video processor using MediaExtractor + MediaCodec + EGL14 + MediaMuxer.
 * Supports:
 *  - video_trim: ultra-fast lossless trim & mute
 *  - video_mp4: smart remux or H.264 re-encode when resizing/compressing
 *  - video_compress: real hardware H.264 bitrate compression & resolution scaling
 */
public class VideoProcessor {

    public interface Progress {
        void onUpdate(int pct, String label);
    }

    public static void process(
            String toolId,
            File inputFile,
            File outputFile,
            JSONObject opts,
            AtomicBoolean cancelled,
            Progress progress
    ) throws Exception {
        if ("video_trim".equals(toolId)) {
            long startUs = Math.round(opts.optDouble("start", 0) * 1_000_000L);
            long endUs = Math.round(opts.optDouble("end", 0) * 1_000_000L);
            boolean mute = opts.optBoolean("mute", false);
            remux(inputFile, outputFile, startUs, endUs, mute, cancelled, progress);
            return;
        }

        boolean mute = opts.optBoolean("mute", false);
        String resStr = opts.optString("resolution", "original");
        int maxH = "original".equals(resStr) ? 0 : parseIntSafe(resStr, 0);

        // Determine if lossless remux suffices (video_mp4 with original size)
        MediaMetadataRetriever mmr = new MediaMetadataRetriever();
        int srcW = 0, srcH = 0, rotation = 0;
        long durationMs = 0;
        int srcBitrate = 0;
        try {
            mmr.setDataSource(inputFile.getAbsolutePath());
            srcW = parseIntSafe(mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH), 0);
            srcH = parseIntSafe(mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT), 0);
            rotation = parseIntSafe(mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION), 0);
            durationMs = parseLongSafe(mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION), 0);
            srcBitrate = parseIntSafe(mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_BITRATE), 0);
        } finally {
            try { mmr.release(); } catch (Exception ignored) {}
        }

        boolean needTranscode = "video_compress".equals(toolId) || maxH > 0;
        if ("video_mp4".equals(toolId) && !needTranscode && isH264Mp4Compatible(inputFile)) {
            remux(inputFile, outputFile, 0, 0, mute, cancelled, progress);
            return;
        }

        // Compute target dimensions (preserving even numbers for H.264!)
        int effW = (rotation == 90 || rotation == 270) ? srcH : srcW;
        int effH = (rotation == 90 || rotation == 270) ? srcW : srcH;
        if (effW <= 0 || effH <= 0) {
            remux(inputFile, outputFile, 0, 0, mute, cancelled, progress);
            return;
        }
        int outW = effW, outH = effH;
        if (maxH > 0 && effH > maxH) {
            double sc = (double) maxH / effH;
            outH = makeEven(maxH);
            outW = makeEven((int) Math.round(effW * sc));
        } else {
            outW = makeEven(outW);
            outH = makeEven(outH);
        }

        int baseBps = srcBitrate > 0 ? srcBitrate : Math.max(800_000, outW * outH * 3);
        int targetBps;
        if ("video_compress".equals(toolId)) {
            String preset = opts.optString("preset", "balanced");
            double factor = "strong".equals(preset) ? 0.25 : "light".equals(preset) ? 0.62 : 0.42;
            targetBps = Math.max(350_000, Math.min(8_000_000, (int) (baseBps * factor)));
        } else {
            String q = opts.optString("quality", "balanced");
            double factor = "high".equals(q) ? 0.90 : "compact".equals(q) ? 0.45 : 0.68;
            targetBps = Math.max(500_000, Math.min(12_000_000, (int) (baseBps * factor)));
        }

        try {
            transcodeH264(inputFile, outputFile, outW, outH, targetBps, rotation, mute, durationMs * 1000L, cancelled, progress);
        } catch (Exception e) {
            if (cancelled.get()) throw e;
            // Safe fallback if a device hardware encoder rejects the format
            if (outputFile.exists()) outputFile.delete();
            remux(inputFile, outputFile, 0, 0, mute, cancelled, progress);
        }
    }

    private static boolean isH264Mp4Compatible(File f) {
        MediaExtractor ex = new MediaExtractor();
        try {
            ex.setDataSource(f.getAbsolutePath());
            for (int i = 0; i < ex.getTrackCount(); i++) {
                String mime = ex.getTrackFormat(i).getString(MediaFormat.KEY_MIME);
                if (mime == null) continue;
                if (mime.startsWith("video/") && !mime.equals(MediaFormat.MIMETYPE_VIDEO_AVC)) return false;
                if (mime.startsWith("audio/") && !mime.equals(MediaFormat.MIMETYPE_AUDIO_AAC)) return false;
            }
            return true;
        } catch (Exception e) {
            return false;
        } finally {
            ex.release();
        }
    }

    private static void remux(
            File inputFile,
            File outputFile,
            long startUs,
            long endUs,
            boolean mute,
            AtomicBoolean cancelled,
            Progress progress
    ) throws Exception {
        MediaExtractor ex = new MediaExtractor();
        MediaMuxer mux = null;
        try {
            ex.setDataSource(inputFile.getAbsolutePath());
            int trackCount = ex.getTrackCount();
            mux = new MediaMuxer(outputFile.getAbsolutePath(), MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);

            int[] trackMap = new int[trackCount];
            int addedTracks = 0;
            long totalDurUs = 1;
            for (int i = 0; i < trackCount; i++) {
                trackMap[i] = -1;
                MediaFormat fmt = ex.getTrackFormat(i);
                String mime = fmt.getString(MediaFormat.KEY_MIME);
                if (mime == null) continue;
                boolean isMp4Video = mime.equals(MediaFormat.MIMETYPE_VIDEO_AVC)
                        || mime.equals(MediaFormat.MIMETYPE_VIDEO_HEVC)
                        || mime.equals(MediaFormat.MIMETYPE_VIDEO_MPEG4);
                boolean isMp4Audio = !mute && mime.equals(MediaFormat.MIMETYPE_AUDIO_AAC);
                if (isMp4Video || isMp4Audio) {
                    if (fmt.containsKey(MediaFormat.KEY_DURATION)) {
                        totalDurUs = Math.max(totalDurUs, fmt.getLong(MediaFormat.KEY_DURATION));
                    }
                    ex.selectTrack(i);
                    trackMap[i] = mux.addTrack(fmt);
                    addedTracks++;
                }
            }
            if (addedTracks == 0) {
                throw new Exception("Unsupported codec for lossless MP4 remux.");
            }

            // Preserve orientation metadata
            MediaMetadataRetriever mmr = new MediaMetadataRetriever();
            try {
                mmr.setDataSource(inputFile.getAbsolutePath());
                int rot = parseIntSafe(mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION), 0);
                if (rot != 0) mux.setOrientationHint(rot);
            } catch (Exception ignored) {
            } finally {
                try { mmr.release(); } catch (Exception ignored) {}
            }

            mux.start();
            if (startUs > 0) ex.seekTo(startUs, MediaExtractor.SEEK_TO_CLOSEST_SYNC);

            ByteBuffer buf = ByteBuffer.allocate(1024 * 1024);
            MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
            long spanUs = (endUs > startUs) ? (endUs - startUs) : Math.max(1, totalDurUs - startUs);
            long basePtsUs = -1L;

            while (!cancelled.get()) {
                int srcIdx = ex.getSampleTrackIndex();
                if (srcIdx < 0) break;
                long sampleTime = ex.getSampleTime();
                if (endUs > startUs && sampleTime > endUs) break;

                int size = ex.readSampleData(buf, 0);
                if (size < 0) break;

                if (trackMap[srcIdx] >= 0) {
                    if (basePtsUs < 0) basePtsUs = sampleTime;
                    info.offset = 0;
                    info.size = size;
                    info.presentationTimeUs = Math.max(0, sampleTime - basePtsUs);
                    int flags = ex.getSampleFlags();
                    info.flags = (flags & MediaExtractor.SAMPLE_FLAG_SYNC) != 0 ? MediaCodec.BUFFER_FLAG_KEY_FRAME : 0;
                    mux.writeSampleData(trackMap[srcIdx], buf, info);
                }
                int pct = (int) Math.min(99, Math.max(0, ((sampleTime - Math.max(0, startUs)) * 100L) / spanUs));
                progress.onUpdate(pct, "Exporting video (" + pct + "%)");
                ex.advance();
            }
            mux.stop();
        } finally {
            try { ex.release(); } catch (Exception ignored) {}
            if (mux != null) try { mux.release(); } catch (Exception ignored) {}
        }
    }

    private static void transcodeH264(
            File inputFile,
            File outputFile,
            int outW,
            int outH,
            int targetBps,
            int rotation,
            boolean mute,
            long totalDurUs,
            AtomicBoolean cancelled,
            Progress progress
    ) throws Exception {
        MediaExtractor ex = new MediaExtractor();
        MediaExtractor audioEx = new MediaExtractor();
        MediaCodec decoder = null;
        MediaCodec encoder = null;
        MediaMuxer mux = null;
        GlTranscodeSurface glSurface = null;

        try {
            ex.setDataSource(inputFile.getAbsolutePath());
            int vTrack = -1;
            MediaFormat vFmt = null;
            for (int i = 0; i < ex.getTrackCount(); i++) {
                MediaFormat f = ex.getTrackFormat(i);
                String m = f.getString(MediaFormat.KEY_MIME);
                if (m != null && m.startsWith("video/")) { vTrack = i; vFmt = f; break; }
            }
            if (vTrack < 0 || vFmt == null) throw new Exception("No video track found");
            ex.selectTrack(vTrack);

            // Configure H.264 encoder
            MediaFormat encFmt = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, outW, outH);
            encFmt.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
            encFmt.setInteger(MediaFormat.KEY_BIT_RATE, targetBps);
            int fps = vFmt.containsKey(MediaFormat.KEY_FRAME_RATE) ? vFmt.getInteger(MediaFormat.KEY_FRAME_RATE) : 30;
            encFmt.setInteger(MediaFormat.KEY_FRAME_RATE, Math.max(15, Math.min(60, fps)));
            encFmt.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 2);

            encoder = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_VIDEO_AVC);
            encoder.configure(encFmt, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
            Surface encSurface = encoder.createInputSurface();
            glSurface = new GlTranscodeSurface(encSurface, outW, outH, rotation);
            encoder.start();

            String vMime = vFmt.getString(MediaFormat.KEY_MIME);
            decoder = MediaCodec.createDecoderByType(vMime);
            decoder.configure(vFmt, glSurface.getInputSurface(), null, 0);
            decoder.start();

            mux = new MediaMuxer(outputFile.getAbsolutePath(), MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
            int outVTrack = -1;
            int outATrack = -1;
            int aTrack = -1;
            if (!mute) {
                audioEx.setDataSource(inputFile.getAbsolutePath());
                for (int i = 0; i < audioEx.getTrackCount(); i++) {
                    MediaFormat af = audioEx.getTrackFormat(i);
                    String am = af.getString(MediaFormat.KEY_MIME);
                    if (am != null && am.equals(MediaFormat.MIMETYPE_AUDIO_AAC)) {
                        aTrack = i;
                        audioEx.selectTrack(i);
                        outATrack = mux.addTrack(af);
                        break;
                    }
                }
            }

            boolean muxStarted = false;
            boolean inputDone = false, decDone = false, encDone = false;
            MediaCodec.BufferInfo decInfo = new MediaCodec.BufferInfo();
            MediaCodec.BufferInfo encInfo = new MediaCodec.BufferInfo();
            long dur = Math.max(1, totalDurUs);

            while (!encDone && !cancelled.get()) {
                if (!inputDone) {
                    int inIdx = decoder.dequeueInputBuffer(10_000);
                    if (inIdx >= 0) {
                        ByteBuffer inBuf = decoder.getInputBuffer(inIdx);
                        int size = ex.readSampleData(inBuf, 0);
                        if (size < 0) {
                            decoder.queueInputBuffer(inIdx, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                            inputDone = true;
                        } else {
                            decoder.queueInputBuffer(inIdx, 0, size, ex.getSampleTime(), 0);
                            ex.advance();
                        }
                    }
                }

                if (!decDone) {
                    int outIdx = decoder.dequeueOutputBuffer(decInfo, 10_000);
                    if (outIdx >= 0) {
                        boolean doRender = decInfo.size != 0;
                        decoder.releaseOutputBuffer(outIdx, doRender);
                        if (doRender) {
                            glSurface.awaitAndRender(decInfo.presentationTimeUs * 1000L);
                            int pct = (int) Math.min(96, Math.max(0, (decInfo.presentationTimeUs * 96L) / dur));
                            progress.onUpdate(pct, "Compressing video (" + pct + "%)");
                        }
                        if ((decInfo.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) {
                            encoder.signalEndOfInputStream();
                            decDone = true;
                        }
                    }
                }

                int eIdx = encoder.dequeueOutputBuffer(encInfo, 10_000);
                if (eIdx == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    if (muxStarted) throw new Exception("Encoder format changed twice");
                    outVTrack = mux.addTrack(encoder.getOutputFormat());
                    mux.start();
                    muxStarted = true;
                } else if (eIdx >= 0) {
                    ByteBuffer eBuf = encoder.getOutputBuffer(eIdx);
                    if ((encInfo.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) != 0) encInfo.size = 0;
                    if (encInfo.size > 0 && muxStarted && eBuf != null) {
                        eBuf.position(encInfo.offset);
                        eBuf.limit(encInfo.offset + encInfo.size);
                        mux.writeSampleData(outVTrack, eBuf, encInfo);
                    }
                    encoder.releaseOutputBuffer(eIdx, false);
                    if ((encInfo.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) encDone = true;
                }
            }

            // Pass-through AAC audio track untouched for crisp sound
            if (!cancelled.get() && muxStarted && aTrack >= 0 && outATrack >= 0) {
                ByteBuffer aBuf = ByteBuffer.allocate(256 * 1024);
                MediaCodec.BufferInfo aInfo = new MediaCodec.BufferInfo();
                while (!cancelled.get()) {
                    int sz = audioEx.readSampleData(aBuf, 0);
                    if (sz < 0) break;
                    aInfo.offset = 0;
                    aInfo.size = sz;
                    aInfo.presentationTimeUs = audioEx.getSampleTime();
                    aInfo.flags = (audioEx.getSampleFlags() & MediaExtractor.SAMPLE_FLAG_SYNC) != 0 ? MediaCodec.BUFFER_FLAG_KEY_FRAME : 0;
                    mux.writeSampleData(outATrack, aBuf, aInfo);
                    audioEx.advance();
                }
            }
            if (muxStarted) mux.stop();
        } finally {
            if (decoder != null) try { decoder.stop(); decoder.release(); } catch (Exception ignored) {}
            if (encoder != null) try { encoder.stop(); encoder.release(); } catch (Exception ignored) {}
            if (glSurface != null) glSurface.release();
            try { ex.release(); } catch (Exception ignored) {}
            try { audioEx.release(); } catch (Exception ignored) {}
            if (mux != null) try { mux.release(); } catch (Exception ignored) {}
        }
    }

    private static int makeEven(int n) {
        return Math.max(2, (n / 2) * 2);
    }

    private static int parseIntSafe(String s, int def) {
        try { return Integer.parseInt(s); } catch (Exception e) { return def; }
    }

    private static long parseLongSafe(String s, long def) {
        try { return Long.parseLong(s); } catch (Exception e) { return def; }
    }

    /** Minimal EGL14 + SurfaceTexture OES shader bridge between decoder & encoder. */
    private static class GlTranscodeSurface implements SurfaceTexture.OnFrameAvailableListener {
        private static final String VS =
                "uniform mat4 uSTMatrix;\n" +
                "attribute vec4 aPosition;\n" +
                "attribute vec4 aTexCoord;\n" +
                "varying vec2 vTexCoord;\n" +
                "void main() {\n" +
                "  gl_Position = aPosition;\n" +
                "  vTexCoord = (uSTMatrix * aTexCoord).xy;\n" +
                "}\n";
        private static final String FS =
                "#extension GL_OES_EGL_image_external : require\n" +
                "precision mediump float;\n" +
                "varying vec2 vTexCoord;\n" +
                "uniform samplerExternalOES sTexture;\n" +
                "void main() { gl_FragColor = texture2D(sTexture, vTexCoord); }\n";

        private EGLDisplay eglDisplay = EGL14.EGL_NO_DISPLAY;
        private EGLContext eglContext = EGL14.EGL_NO_CONTEXT;
        private EGLSurface eglSurface = EGL14.EGL_NO_SURFACE;
        private SurfaceTexture surfaceTexture;
        private Surface inputSurface;
        private int program, texId, uSTMatrix, aPos, aTex;
        private final float[] stMatrix = new float[16];
        private final FloatBuffer quadBuf;
        private final Object frameLock = new Object();
        private boolean frameAvailable = false;

        GlTranscodeSurface(Surface encoderSurface, int width, int height, int rotation) {
            float[] quad = {
                    -1f, -1f, 0f, 0f,
                     1f, -1f, 1f, 0f,
                    -1f,  1f, 0f, 1f,
                     1f,  1f, 1f, 1f,
            };
            quadBuf = ByteBuffer.allocateDirect(quad.length * 4).order(ByteOrder.nativeOrder()).asFloatBuffer();
            quadBuf.put(quad).position(0);

            eglDisplay = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
            int[] ver = new int[2];
            EGL14.eglInitialize(eglDisplay, ver, 0, ver, 1);

            int[] attribList = {
                    EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8, EGL14.EGL_BLUE_SIZE, 8,
                    EGL14.EGL_ALPHA_SIZE, 8, EGL14.EGL_RENDERABLE_TYPE, EGL14.EGL_OPENGL_ES2_BIT,
                    0x3142, 1, EGL14.EGL_NONE
            };
            EGLConfig[] configs = new EGLConfig[1];
            int[] num = new int[1];
            EGL14.eglChooseConfig(eglDisplay, attribList, 0, configs, 0, 1, num, 0);

            int[] ctxAttribs = { EGL14.EGL_CONTEXT_CLIENT_VERSION, 2, EGL14.EGL_NONE };
            eglContext = EGL14.eglCreateContext(eglDisplay, configs[0], EGL14.EGL_NO_CONTEXT, ctxAttribs, 0);
            eglSurface = EGL14.eglCreateWindowSurface(eglDisplay, configs[0], encoderSurface, new int[]{ EGL14.EGL_NONE }, 0);
            EGL14.eglMakeCurrent(eglDisplay, eglSurface, eglSurface, eglContext);

            int vs = compileShader(GLES20.GL_VERTEX_SHADER, VS);
            int fs = compileShader(GLES20.GL_FRAGMENT_SHADER, FS);
            program = GLES20.glCreateProgram();
            GLES20.glAttachShader(program, vs);
            GLES20.glAttachShader(program, fs);
            GLES20.glLinkProgram(program);
            uSTMatrix = GLES20.glGetUniformLocation(program, "uSTMatrix");
            aPos = GLES20.glGetAttribLocation(program, "aPosition");
            aTex = GLES20.glGetAttribLocation(program, "aTexCoord");

            int[] tex = new int[1];
            GLES20.glGenTextures(1, tex, 0);
            texId = tex[0];
            GLES20.glBindTexture(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, texId);
            GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_LINEAR);
            GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_LINEAR);
            GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE);
            GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);

            surfaceTexture = new SurfaceTexture(texId);
            surfaceTexture.setOnFrameAvailableListener(this);
            inputSurface = new Surface(surfaceTexture);
            Matrix.setIdentityM(stMatrix, 0);
            GLES20.glViewport(0, 0, width, height);
        }

        Surface getInputSurface() {
            return inputSurface;
        }

        @Override
        public void onFrameAvailable(SurfaceTexture st) {
            synchronized (frameLock) {
                frameAvailable = true;
                frameLock.notifyAll();
            }
        }

        void awaitAndRender(long nsec) throws Exception {
            synchronized (frameLock) {
                long deadline = System.currentTimeMillis() + 2500;
                while (!frameAvailable && System.currentTimeMillis() < deadline) {
                    frameLock.wait(100);
                }
                if (!frameAvailable) return;
                frameAvailable = false;
            }
            surfaceTexture.updateTexImage();
            surfaceTexture.getTransformMatrix(stMatrix);

            GLES20.glClearColor(0f, 0f, 0f, 1f);
            GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT);
            GLES20.glUseProgram(program);
            GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
            GLES20.glBindTexture(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, texId);
            GLES20.glUniformMatrix4fv(uSTMatrix, 1, false, stMatrix, 0);

            quadBuf.position(0);
            GLES20.glVertexAttribPointer(aPos, 2, GLES20.GL_FLOAT, false, 16, quadBuf);
            GLES20.glEnableVertexAttribArray(aPos);
            quadBuf.position(2);
            GLES20.glVertexAttribPointer(aTex, 2, GLES20.GL_FLOAT, false, 16, quadBuf);
            GLES20.glEnableVertexAttribArray(aTex);

            GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4);
            EGLExt.eglPresentationTimeANDROID(eglDisplay, eglSurface, nsec);
            EGL14.eglSwapBuffers(eglDisplay, eglSurface);
        }

        private int compileShader(int type, String src) {
            int s = GLES20.glCreateShader(type);
            GLES20.glShaderSource(s, src);
            GLES20.glCompileShader(s);
            return s;
        }

        void release() {
            if (inputSurface != null) { inputSurface.release(); inputSurface = null; }
            if (surfaceTexture != null) { surfaceTexture.release(); surfaceTexture = null; }
            if (eglDisplay != EGL14.EGL_NO_DISPLAY) {
                EGL14.eglMakeCurrent(eglDisplay, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT);
                if (eglSurface != EGL14.EGL_NO_SURFACE) EGL14.eglDestroySurface(eglDisplay, eglSurface);
                if (eglContext != EGL14.EGL_NO_CONTEXT) EGL14.eglDestroyContext(eglDisplay, eglContext);
                EGL14.eglTerminate(eglDisplay);
                eglDisplay = EGL14.EGL_NO_DISPLAY;
            }
        }
    }
}
