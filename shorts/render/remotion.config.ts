import {Config} from '@remotion/cli/config';
// three.js needs WebGL: ANGLE uses the GPU on Windows when it can.
Config.setChromiumOpenGlRenderer('angle');
Config.setVideoImageFormat('jpeg');
