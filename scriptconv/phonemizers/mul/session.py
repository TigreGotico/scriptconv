"""The ONNX Runtime session of a model file."""

# An ONNX Runtime execution provider name. A caller that wants CUDA passes providers=.
ProviderSpec = str


def make_session(model_path, providers=None):
    import onnxruntime
    if providers is None:
        providers = ["CPUExecutionProvider"]
    return onnxruntime.InferenceSession(model_path, providers=list(providers))
