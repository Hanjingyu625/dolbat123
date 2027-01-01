from setuptools import setup

package_name = 'dolbat_hardware'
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
    description='Mock drive and arm hardware and a receive-only SocketCAN reader.',
    license='Proprietary',
    tests_require=['pytest'],
    entry_points={'console_scripts': [
        'mock_hardware = dolbat_hardware.mock:main',
        'can_monitor = dolbat_hardware.can_monitor:main',
    ]},
)
