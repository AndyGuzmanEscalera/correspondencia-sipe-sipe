import 'dart:typed_data';
import 'package:correspondencia_api/correspondencia_api.dart';
import 'package:correspondencia_sipe_sipe/injection/get_it.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';

class EmployeePhotoAvatar extends StatelessWidget {
  const EmployeePhotoAvatar({required this.employeeId, required this.name, this.radius = 16, super.key});
  final String employeeId;
  final String name;
  final double radius;
  String get _initials {
    final items = name.trim().split(RegExp(r'\s+')).where((item) => item.isNotEmpty).toList();
    return items.isEmpty ? '?' : (items.length == 1 ? items.first[0] : '${items.first[0]}${items.last[0]}').toUpperCase();
  }
  Future<Uint8List?> _load() async {
    try {
      final result = await sl<ApiMethod>(instanceName: 'mainApi').dio.get<List<int>>(
        '/admin/employees/${Uri.encodeComponent(employeeId)}/photo', options: Options(responseType: ResponseType.bytes));
      return result.data == null || result.data!.isEmpty ? null : Uint8List.fromList(result.data!);
    } catch (_) { return null; }
  }
  @override
  Widget build(BuildContext context) => FutureBuilder<Uint8List?>(future: _load(), builder: (context, image) => CircleAvatar(
    radius: radius, backgroundImage: image.data == null ? null : MemoryImage(image.data!), child: image.data == null ? Text(_initials) : null));
}
