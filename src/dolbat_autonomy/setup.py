from glob import glob

from setuptools import find_packages, setup

package_name = 'dolbat_autonomy'
setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml', 'README.md']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Dolbat',
    maintainer_email='maintainers@example.com',
    description='Camera inputs, autonomous missions and velocity commands for Dolbat V.',
    license='Proprietary',
    tests_require=['pytest'],
    entry_points={'console_scripts': [
        'mission_manager = dolbat_autonomy.mission_manager:main',
        'demo_camera = dolbat_autonomy.demo_camera:main',
    ]},
)
