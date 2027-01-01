from setuptools import setup

package_name = 'dolbat_control'
setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Dolbat',
    maintainer_email='maintainers@example.com',
    description='DS4 manual control and differential track kinematics.',
    license='Proprietary',
    tests_require=['pytest'],
    entry_points={'console_scripts': [
        'ds4 = dolbat_control.teleop:main',
        'tracks = dolbat_control.tracks:main',
    ]},
)
