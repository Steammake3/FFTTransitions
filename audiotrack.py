import librosa
import sounddevice as sd
import soundfile as sf
import numpy as np

N_FFT = 2048
HOP_SIZE = 512
WINDOW_SHAPE = "hann"
FFT_SIZE = (N_FFT // HOP_SIZE - 1) * HOP_SIZE + N_FFT
FADE_LEN = 64 #Samples

def lerp(a, b, t): return (b-a)*t + a

def wrap_phase(x): return (x + np.pi) % (2 * np.pi) - np.pi #Wrap to (-pi, pi]

def slerp(a, b, t, time_continuous = False):
    """Circular interpolation between two complex numbers"""
    a_phase = np.angle(a)
    b_phase = np.angle(b)

    if time_continuous: phase_diff = np.unwrap(b_phase - a_phase)
    else: phase_diff = wrap_phase(b_phase - a_phase)

    final_phase = a_phase + phase_diff * t

    return lerp(np.abs(a), np.abs(b), t) * np.exp(1j * final_phase)

errored, _ = sf.read(file = "./ErrorSound.wav")

def error_occured():
    sd.play(errored.T, 44100)

class AudioTrack:

    def __init__(self, path : str | None = None):
        self.load(path)

    def mark_as_unloaded(self):
        self.loaded_all_but_bpm = False
        self.loaded = False

    def load(self, path : str, quietness : float = 1):
        self.path = path
        self.loaded_all_but_bpm = False
        self.loaded = False
        self.bpm = None
        self.length_in_beats = None
        
        if (path is not None):
            self.samples, self.sample_rate = librosa.load(path=self.path, sr=None, mono = False)

            self.samples *= quietness

            if self.samples.ndim == 1: self.samples = self.samples[np.newaxis, :]

            self.duration = self.samples.shape[1] / self.sample_rate

            self.stft = []

            for channel in self.samples: #Bcz librosa can only do mono FFT
                self.stft.append(
                    librosa.stft(channel, n_fft=N_FFT, hop_length=HOP_SIZE, window=WINDOW_SHAPE, center=False)
                )

            self.stft = np.array(self.stft)

            self.pv_prev_phase = 0 #Phase vocoder shenanigans
            self.pv_phase = 0

            self.reset_vocoder(0) #Do this twice to avodi the first frame being uninited
            
            self.loaded_all_but_bpm = True

    def set_BPM(self, bpm):
        self.bpm = bpm

    def reset_vocoder(self, start_frame_dude):
        start_frame_dude = int(np.clip(start_frame_dude, 0, self.stft.shape[2]-1))

        phase = np.angle(self.stft[:, :, start_frame_dude])

        self.pv_prev_phase = phase.copy()
        self.pv_phase = phase.copy()

    def alter_rate(self, stft_frames, rate):

        retval = np.zeros_like(stft_frames)

        for i in range(stft_frames.shape[2]):
            frame = stft_frames[:, :, i]
            phase = np.angle(frame)

            expected_bin_phase = (2.0 * np.pi * np.arange(N_FFT // 2 + 1) * HOP_SIZE / N_FFT)
            phase_change = phase - self.pv_prev_phase
            accumed_error = phase_change - (expected_bin_phase * rate)

            accumed_error = wrap_phase(accumed_error)

            self.pv_phase += accumed_error / rate + expected_bin_phase
            corrected_frame = np.abs(frame) * np.exp(1.0j * self.pv_phase)

            self.pv_prev_phase = phase
            retval[:, :, i] = corrected_frame

        return retval

class Player:

    INDEX_A, INDEX_B = 0, 1

    def __init__(self):
        self.stream = None
        self.mix_beats = 0
        self.alpha = 0

        self.audioA = AudioTrack()
        self.audioB = AudioTrack()

        self.progress = 0
        self.like_rn_bpm = self.audioA.bpm

        self.playing = False
        self.previous_audio = None

    def callback(self, outdata, frames, time, status):

        dt = frames/self.audioA.sample_rate

        if (self.progress>0.999):
            outdata.fill(0)
            self.stop()
            return
        audio = self.mixer(frames)

        self.mix_beats += self.like_rn_bpm * dt / 60
        
        outdata[:] = audio

        self.set_progress()

    def play(self):
        if not (self.audioA.loaded and self.audioB.loaded): return

        if self.stream is None:
            self.stream = sd.OutputStream(self.audioA.sample_rate, channels=2,
                                          callback=self.callback, blocksize=HOP_SIZE * 2)

        self.stream.start()
        self.playing = True

    def stop(self):
        self.playing = False
        self.stream.stop()

    def play_pause(self):
        if self.playing: self.stop()
        else: self.play()

    def seek(self, percentage):
        self.mix_beats = percentage * self.current_duration() * self.like_rn_bpm / 60

        self.audioA.reset_vocoder(self.beats_to_frames(self.mix_beats))
        self.audioB.reset_vocoder(self.beats_to_frames(self.mix_beats))

        self.progress = percentage
        self.previous_audio = None

    def mixer(self, next_frame_amount):
        #TODO for rn
        spectraA = self.get_chunky_cheese(next_frame_amount, Player.INDEX_A, self.mix_beats)
        spectraB = self.get_chunky_cheese(next_frame_amount, Player.INDEX_B, self.mix_beats)

        #spectraA = self.audioA.alter_rate(spectraA, self.like_rn_bpm/self.audioA.bpm)
        #spectraB = self.audioB.alter_rate(spectraB, self.like_rn_bpm/self.audioB.bpm)

        true_alpha = self.easing()

        spectraMix = slerp(spectraA, spectraB, true_alpha)
        """spectraMix = (
            lerp(np.abs(spectraA), np.abs(spectraB), true_alpha)
            * np.exp(1j * np.angle(spectraA))
        )"""

        audioL = librosa.istft(spectraMix[0], n_fft=N_FFT, hop_length=HOP_SIZE, window=WINDOW_SHAPE)
        audioR = librosa.istft(spectraMix[1], n_fft=N_FFT, hop_length=HOP_SIZE, window=WINDOW_SHAPE)

        audio =  np.stack((audioL[:next_frame_amount], audioR[:next_frame_amount]), axis=1)

        return audio

    def get_chunky_cheese(self, next_frame_amount, which_song, start_beat):
        whichis = self.audioA

        if which_song == self.INDEX_B: whichis = self.audioB

        num_hops = next_frame_amount // HOP_SIZE + N_FFT // HOP_SIZE - 1

        bps = self.like_rn_bpm / 60 / whichis.sample_rate #Beats per sample . Space
        beats_in_range = (start_beat + np.arange(num_hops) * bps * HOP_SIZE)

        beats_to_seconds = beats_in_range * 60 / whichis.bpm
        location_o_frames = beats_to_seconds * whichis.sample_rate / HOP_SIZE

        if start_beat >= whichis.length_in_beats:
            print("SONG ENDED:", whichis.path, start_beat)

        if np.any(np.abs(location_o_frames - np.round(location_o_frames)) < 1e-6):
            #print("FRAME BOUNDARY:", location_o_frames)
            pass

        #Tip: replace beats_to_seconds with beats_in_range for an odd effect

        left = np.floor(location_o_frames).astype(int); left = np.clip(left, 0, whichis.stft.shape[2]-1)
        right = left + 1; right = np.clip(right, 0, whichis.stft.shape[2]-1)
        fract = location_o_frames - left

        l_spectra = whichis.stft[:, :, left]; r_spectra = whichis.stft[:, :, right]

        fract = fract[np.newaxis, np.newaxis, :]

        retval = slerp(l_spectra, r_spectra, fract)

        return retval

    def set_alpha(self, a):
        self.alpha = a
        if self.audioA.loaded and self.audioB.loaded:
            self.like_rn_bpm = lerp(self.audioA.bpm, self.audioB.bpm, a)

    def current_duration(self):
        return lerp(self.audioA.duration, self.audioB.duration, self.alpha)

    def set_progress(self):
        if self.audioA.loaded and self.audioB.loaded:
            self.progress = lerp(self.mix_beats / self.audioA.length_in_beats, 
                                     self.mix_beats / self.audioB.length_in_beats, self.alpha)

    def easing(self):
        return -0.5 * np.sin((self.alpha+0.5)*np.pi)+0.5

    def beats_to_frames(self, beats):
        return beats * 60 / self.like_rn_bpm * self.audioA.sample_rate / HOP_SIZE