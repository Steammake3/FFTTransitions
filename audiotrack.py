import librosa
import sounddevice as sd
import soundfile as sf
import numpy as np

def lerp(a, b, t): return (b-a)*t + a

errored, _ = sf.read(file = "./ErrorSound.wav")

def error_occured():
    sd.play(errored.T, 44100)

class AudioTrack:

    def __init__(self, path : str | None = None):
        self.load(path)

    def load(self, path : str):
        self.path = path
        self.loaded_all_but_bpm = False
        self.loaded = False
        self.bpm = None
        self.length_in_beats = None
        
        if (path is not None):
            self.samples, self.sample_rate = librosa.load(path=self.path, sr=None, mono = False)

            if self.samples.ndim == 1: self.samples = self.samples[np.newaxis, :]

            self.duration = self.samples.shape[1] / self.sample_rate
            
            self.loaded_all_but_bpm = True

    def set_BPM(self, bpm):
        self.bpm = bpm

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

        #FFT nonsense
        self.n_fft = 2048
        self.size_of_hop = 512

        self.window = "hann" #Idk exactly why but this gives decent results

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
            self.stream = sd.OutputStream(self.audioA.sample_rate, channels=2, callback=self.callback, blocksize=self.n_fft)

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
        self.progress = percentage

    def mixer(self, next_frame_amount):
        #TODO for rn
        chunkA = self.get_chunky_cheese(next_frame_amount, Player.INDEX_A, self.mix_beats)
        chunkB = self.get_chunky_cheese(next_frame_amount, Player.INDEX_B, self.mix_beats)

        true_alpha = self.easing()

        return np.clip(lerp(chunkA, chunkB, true_alpha), -1.0, 1.0)

    def get_chunky_cheese(self, next_frame_amount, which_song, start_beat):
        whichis = self.audioA

        if which_song == self.INDEX_B: whichis = self.audioB

        bps = self.like_rn_bpm / 60 / whichis.sample_rate #Beats per sample . Space
        beats_in_range = (start_beat + np.arange(next_frame_amount) * bps)

        beats_to_seconds = beats_in_range * 60 / whichis.bpm
        location_o_samples = beats_to_seconds * whichis.sample_rate

        #Tip: replace beats_to_seconds with beats_in_range for an odd effect

        left = np.floor(location_o_samples).astype(int); left = np.clip(left, 0, whichis.samples.shape[1]-1)
        right = left + 1; right = np.clip(right, 0, whichis.samples.shape[1]-1)
        fract = location_o_samples - left

        l_samps = whichis.samples[:, left]; r_samps = whichis.samples[:, right]

        retval =  l_samps * (1-fract) + r_samps * (fract)

        if retval.shape[1] < next_frame_amount:
            padderinator = np.zeros((retval.shape[0], next_frame_amount), dtype=retval.dtype)
            padderinator[:, :retval.shape[1]] = retval
            retval = padderinator

        return retval.T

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