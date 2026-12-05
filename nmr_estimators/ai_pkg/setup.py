import re
from setuptools import setup

VERSION = re.search(r'__version__ = "([^"]+)"', open("unh_pol_estimator/__init__.py").read()).group(1)

setup(
    name="unh_pol_estimator",
    version=VERSION,
    description="Simulation-trained deuteron vector-polarization estimator for UNH d-butanol Q-meter NMR sweeps (frozen)",
    packages=["unh_pol_estimator"],
    package_data={"unh_pol_estimator": ["data/*", "data/blind/*"]},
    python_requires=">=3.9",
    install_requires=["numpy>=1.21", "scipy>=1.7", "torch>=1.12", "pandas>=1.3", "matplotlib>=3.3"],
)
