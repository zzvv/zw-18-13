<template>
  <div>
    <el-card class="search-card" shadow="never">
      <el-form :model="searchForm" inline @submit.prevent>
        <el-form-item label="目的地">
          <el-input v-model="searchForm.destination" placeholder="请输入目的地" clearable style="width: 180px;" />
        </el-form-item>
        <el-form-item label="申请人">
          <el-input v-model="searchForm.applicant_name" placeholder="请输入申请人" clearable style="width: 160px;" />
        </el-form-item>
        <el-form-item label="创建时间">
          <el-date-picker
            v-model="searchForm.dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            style="width: 280px;"
          />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="searchForm.status" placeholder="全部状态" clearable style="width: 140px;">
            <el-option label="待派车" value="pending" />
            <el-option label="已派车" value="assigned" />
            <el-option label="进行中" value="in_progress" />
            <el-option label="已完成" value="completed" />
            <el-option label="已取消" value="cancelled" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">
            <el-icon><Search /></el-icon>
            搜索
          </el-button>
          <el-button @click="handleReset">
            <el-icon><Refresh /></el-icon>
            重置
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <div class="toolbar">
      <el-button type="primary" @click="openCreate()">
        <el-icon><Plus /></el-icon>
        新增调度
      </el-button>
      <span class="total-tip">共 <b>{{ pageData.total }}</b> 条记录</span>
    </div>

    <el-table
      :data="pageData.items"
      size="small"
      border
      v-loading="loading"
      @sort-change="handleSortChange"
      :default-sort="{ prop: defaultSort.prop, order: defaultSort.order }"
    >
      <el-table-column prop="order_no" label="调度单号" width="170" sortable="custom" />
      <el-table-column prop="destination" label="目的地" sortable="custom" />
      <el-table-column prop="purpose" label="用途" />
      <el-table-column prop="applicant_name" label="申请人" width="100" sortable="custom" />
      <el-table-column prop="applicant_dept" label="申请部门" width="120" />
      <el-table-column prop="planned_start" label="计划出发" width="160" sortable="custom">
        <template #default="{ row }">
          {{ row.planned_start ? formatDateTime(row.planned_start) : '-' }}
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="90" sortable="custom">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)" size="small">{{ statusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="vehicle" label="车辆" width="120">
        <template #default="{ row }">{{ row.vehicle?.plate_no || '-' }}</template>
      </el-table-column>
      <el-table-column prop="driver" label="司机" width="100">
        <template #default="{ row }">{{ row.driver?.name || '-' }}</template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="160" sortable="custom">
        <template #default="{ row }">
          {{ formatDateTime(row.created_at) }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button v-if="row.status === 'pending'" size="small" text type="primary" @click="openAssign(row)">派车</el-button>
          <el-button v-if="row.status === 'assigned'" size="small" text type="primary" @click="openStart(row)">出车</el-button>
          <el-button v-if="row.status === 'in_progress'" size="small" text type="success" @click="openComplete(row)">还车</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="pagination-wrap">
      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.page_size"
        :page-sizes="[10, 20, 50, 100]"
        :total="pageData.total"
        layout="total, sizes, prev, pager, next, jumper"
        background
        @size-change="handlePageChange"
        @current-change="handlePageChange"
      />
    </div>

    <el-dialog v-model="createVisible" title="新增调度单" width="520px">
      <el-form :model="createForm" label-width="100px">
        <el-form-item label="目的地"><el-input v-model="createForm.destination" /></el-form-item>
        <el-form-item label="用途"><el-input v-model="createForm.purpose" /></el-form-item>
        <el-form-item label="申请人"><el-input v-model="createForm.applicant_name" /></el-form-item>
        <el-form-item label="申请部门"><el-input v-model="createForm.applicant_dept" /></el-form-item>
        <el-form-item label="计划开始">
          <el-date-picker v-model="createForm.planned_start" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" style="width: 100%" />
        </el-form-item>
        <el-form-item label="计划结束">
          <el-date-picker v-model="createForm.planned_end" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCreate">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="assignVisible" title="派车" width="440px">
      <el-form :model="assignForm" label-width="80px">
        <el-form-item label="车辆">
          <el-select v-model="assignForm.vehicle_id" style="width: 100%">
            <el-option v-for="v in availableVehicles" :key="v.id" :label="v.plate_no" :value="v.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="司机">
          <el-select v-model="assignForm.driver_id" style="width: 100%">
            <el-option v-for="d in drivers" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="assignVisible = false">取消</el-button>
        <el-button type="primary" @click="submitAssign">确认</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="startVisible" title="出车确认" width="400px">
      <el-form :model="startForm" label-width="100px">
        <el-form-item label="当前里程">
          <el-input v-model="startForm.start_mileage" type="number" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="startVisible = false">取消</el-button>
        <el-button type="primary" @click="submitStart">确认出车</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="completeVisible" title="还车确认" width="480px">
      <el-form :model="completeForm" label-width="100px">
        <el-form-item label="结束里程"><el-input v-model="completeForm.end_mileage" type="number" /></el-form-item>
        <el-form-item label="油费"><el-input v-model="completeForm.fuel_cost" type="number" /></el-form-item>
        <el-form-item label="过路费"><el-input v-model="completeForm.toll_cost" type="number" /></el-form-item>
        <el-form-item label="停车费"><el-input v-model="completeForm.parking_cost" type="number" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="completeVisible = false">取消</el-button>
        <el-button type="primary" @click="submitComplete">确认还车</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, Refresh, Plus } from '@element-plus/icons-vue'
import { listDispatch, createDispatch, assignDispatch, startDispatch, completeDispatch } from '../api/dispatch.js'
import { listVehicles } from '../api/vehicle.js'
import { listDrivers } from '../api/driver.js'

const loading = ref(false)
const availableVehicles = ref([])
const drivers = ref([])

const searchForm = reactive({
  destination: '',
  applicant_name: '',
  dateRange: [],
  status: '',
})

const defaultSort = { prop: 'created_at', order: 'descending' }

const pagination = reactive({
  page: 1,
  page_size: 10,
  sort_by: 'created_at',
  sort_order: 'desc',
})

const pageData = reactive({
  items: [],
  total: 0,
  page: 1,
  page_size: 10,
  total_pages: 0,
})

const createVisible = ref(false)
const createForm = ref({})
const assignVisible = ref(false)
const assignForm = ref({})
const currentAssignId = ref(null)
const startVisible = ref(false)
const startForm = ref({})
const currentStartId = ref(null)
const completeVisible = ref(false)
const completeForm = ref({})
const currentCompleteId = ref(null)

const SORT_PROP_MAP = {
  order_no: 'order_no',
  destination: 'destination',
  applicant_name: 'applicant_name',
  planned_start: 'planned_start',
  status: 'status',
  created_at: 'created_at',
}

function statusText(s) {
  const map = { pending: '待派车', assigned: '已派车', in_progress: '进行中', completed: '已完成', cancelled: '已取消' }
  return map[s] || s
}
function statusType(s) {
  const map = { pending: 'info', assigned: 'warning', in_progress: 'primary', completed: 'success', cancelled: 'danger' }
  return map[s] || 'info'
}

function formatDateTime(val) {
  if (!val) return '-'
  const d = new Date(val)
  const pad = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function buildParams() {
  const params = {
    page: pagination.page,
    page_size: pagination.page_size,
    sort_by: pagination.sort_by,
    sort_order: pagination.sort_order,
  }
  if (searchForm.destination) params.destination = searchForm.destination
  if (searchForm.applicant_name) params.applicant_name = searchForm.applicant_name
  if (searchForm.dateRange && searchForm.dateRange.length === 2) {
    params.start_date = searchForm.dateRange[0]
    params.end_date = searchForm.dateRange[1]
  }
  if (searchForm.status) params.status = searchForm.status
  return params
}

async function load() {
  loading.value = true
  try {
    const res = await listDispatch(buildParams())
    Object.assign(pageData, res)
  } catch (e) {
    ElMessage.error('加载调度单列表失败')
    console.error(e)
  } finally {
    loading.value = false
  }
}

async function loadOptions() {
  try {
    const vs = await listVehicles()
    availableVehicles.value = vs.filter(v => v.status === 'available')
    drivers.value = await listDrivers()
  } catch (e) {
    console.error(e)
  }
}

function handleSearch() {
  pagination.page = 1
  load()
}

function handleReset() {
  searchForm.destination = ''
  searchForm.applicant_name = ''
  searchForm.dateRange = []
  searchForm.status = ''
  pagination.page = 1
  pagination.sort_by = 'created_at'
  pagination.sort_order = 'desc'
  defaultSort.prop = 'created_at'
  defaultSort.order = 'descending'
  load()
}

function handleSortChange({ prop, order }) {
  if (!order) {
    pagination.sort_by = 'created_at'
    pagination.sort_order = 'desc'
  } else {
    pagination.sort_by = SORT_PROP_MAP[prop] || 'created_at'
    pagination.sort_order = order === 'ascending' ? 'asc' : 'desc'
  }
  load()
}

function handlePageChange() {
  load()
}

function openCreate() {
  createForm.value = {}
  createVisible.value = true
}
async function submitCreate() {
  try {
    await createDispatch(createForm.value)
    createVisible.value = false
    ElMessage.success('创建成功')
    await load()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '创建失败')
  }
}

function openAssign(row) {
  currentAssignId.value = row.id
  assignForm.value = {}
  assignVisible.value = true
}
async function submitAssign() {
  try {
    await assignDispatch(currentAssignId.value, assignForm.value)
    assignVisible.value = false
    ElMessage.success('派车成功')
    await load()
    await loadOptions()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '派车失败')
  }
}

function openStart(row) {
  currentStartId.value = row.id
  startForm.value = { start_mileage: row.vehicle?.current_mileage || 0 }
  startVisible.value = true
}
async function submitStart() {
  try {
    await startDispatch(currentStartId.value, startForm.value)
    startVisible.value = false
    ElMessage.success('出车成功')
    await load()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '出车失败')
  }
}

function openComplete(row) {
  currentCompleteId.value = row.id
  completeForm.value = { end_mileage: '', fuel_cost: 0, toll_cost: 0, parking_cost: 0 }
  completeVisible.value = true
}
async function submitComplete() {
  try {
    await completeDispatch(currentCompleteId.value, completeForm.value)
    completeVisible.value = false
    ElMessage.success('还车成功')
    await load()
    await loadOptions()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '还车失败')
  }
}

onMounted(() => {
  load()
  loadOptions()
})
</script>

<style scoped>
.search-card { margin-bottom: 12px; }
.toolbar { margin-bottom: 12px; display: flex; align-items: center; gap: 12px; }
.total-tip { color: #606266; font-size: 13px; }
.pagination-wrap { margin-top: 16px; display: flex; justify-content: flex-end; }
</style>
