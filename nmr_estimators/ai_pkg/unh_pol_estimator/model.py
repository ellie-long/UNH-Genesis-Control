"""Network architecture of the frozen estimator (dnn_extra, 2 x 451 input channels)."""
import torch
from torch import nn

BINS = 451


class ExtraLayerPolarizationDNN(nn.Module):
    def __init__(self, bins=BINS):
        super().__init__()
        self.net = nn.Sequential(
            nn.Flatten(), nn.Linear(2 * bins, 256), nn.GELU(),
            nn.Linear(256, 192), nn.GELU(), nn.Linear(192, 128), nn.GELU(),
            nn.Linear(128, 64), nn.GELU(), nn.Linear(64, 1),
        )

    def forward(self, x):
        return self.net(x)


def load_network(path):
    ck = torch.load(path, map_location="cpu", weights_only=True)
    if ck["arch"] != "dnn_extra" or ck["feat"] != "proj":
        raise ValueError(f"unsupported checkpoint {path}: {ck['arch']}/{ck['feat']}")
    m = ExtraLayerPolarizationDNN(ck["bins"])
    m.load_state_dict(ck["state"])
    m.eval()
    return m, ck
