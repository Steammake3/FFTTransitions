import librosa
import sounddevice as sd
import numpy as np

def lerp(a, b, t): return (b-a)*t + a

class AudioTrack:

    def __init__(self, path : str | None = None):
        self.load(path)

    def load(self, path : str):
        self.path = path
        self.loaded = False
        self.bpm = None
        
        if (path is not None):
            self.samples, self.sample_rate = librosa.load(path=self.path, sr=None, mono = False)

            if self.samples.ndim == 1: self.samples = self.samples[np.newaxis, :]

            self.duration = self.samples.shape[1] / self.sample_rate

            self.loaded = True

    def set_BPM(self, bpm):
        self.bpm = bpm

class Player:

    INDEX_A, INDEX_B = 0, 1

    def __init__(self):
        self.stream = None
        self.position = 0
        self.alpha = 0

        self.audioA = AudioTrack()
        self.audioB = AudioTrack()

        self.max_len = max(self.audioA.samples.shape[1], self.audioA.samples.shape[1])

        self.progress = 0
        self.like_rn_bpm = self.audioA.bpm

        self.playing = False

        #FFT nonsense
        self.n_fft = 2048
        self.size_of_hop = 512

        self.window = "hann" #Idk exactly why but this gives decent results

    def callback(self, outdata, frames, time, status):
        if (self.progress>0.999):
            outdata.fill(0)
            self.stop()
            return
        audio = self.mixer(frames)

        outdata[:] = audio

        self.position += frames
        self.progress = (self.position / self.max_len)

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
        self.position = int(percentage * self.audioA.samples.shape[1])
        self.progress = percentage

    def mixer(self, next_frame_amount):
        #TODO for rn
        chunkA = self.get_chunky_cheese(next_frame_amount, Player.INDEX_A)
        chunkB = self.get_chunky_cheese(next_frame_amount, Player.INDEX_B)

        true_alpha = np.sin(self.alpha * np.pi / 2)

        return np.clip(lerp(chunkA, chunkB, true_alpha), -1, 1)

    def get_chunky_cheese(self, next_frame_amount, which_song):
        whichis = self.audioA

        if which_song == self.INDEX_B: whichis = self.audioB

        position = self.position

        retval =  whichis.samples[:, position:position+next_frame_amount]

        if retval.shape[1] < next_frame_amount:
            padderinator = np.zeros((retval.shape[0], next_frame_amount), dtype=retval.dtype)
            padderinator[:, :retval.shape[1]] = retval
            retval = padderinator

        return retval.T

    def set_alpha(self, a):
        self.alpha = a
        self.like_rn_bpm = lerp(self.audioA.bpm, self.audioB.bpm, a)