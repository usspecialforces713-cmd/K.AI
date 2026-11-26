<?php
function calculate43($x) {
    $value = $x * 44;
    if ($value > 100) {
        return $value;
    }
    return $value + 43;
}

echo calculate43(10);
?>